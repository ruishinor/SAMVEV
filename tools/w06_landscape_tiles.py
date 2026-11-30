"""Compile preserved W02/W06 landscape boundaries into existing Nordic LAEA tiles.

No network access, no source or surface material modification. Boundaries depict mapped
extents, not individual plants, crops or ownership. Pilot edges are never depicted.
"""
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from pyproj import Transformer
from shapely import make_valid, union_all
from shapely.geometry import box, shape, mapping, LineString
from shapely.ops import transform
from shapely.strtree import STRtree

from d05_landcover import ROOT, REGIONS, CRS, bounds, digest, save_json
from d04_water_prep import parts
from surface_tiles import SPAN_KM

OUT = ROOT / "web/terrain/landscape"
W02 = ROOT / "data/prepared/w02/n50"
W06 = ROOT / "data/prepared/w06/herning"
D04 = ROOT / "data/prepared/d04/n50"
KINDS = {"Skog": "forest", "DyrketMark": "cultivated", "Myr": "marsh", "ÅpentOmråde": "open-land"}
SIZE = SPAN_KM * 1000
PILOTS = ("oslo-lillestrom", "aurland", "herning")
FORWARD = Transformer.from_crs("EPSG:4326", CRS, always_xy=True).transform


def load(path):
    if path.suffix == ".gz":
        with gzip.open(path, "rt", encoding="utf-8") as f:
            return json.load(f)
    return json.loads(path.read_text(encoding="utf-8"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def verified(path, spec):
    require(path.stat().st_size == spec["bytes"] and digest(path) == spec["sha256"],
            f"Source asset identity mismatch: {path}")
    return load(path)


def source_rows(pilot):
    if pilot == "herning":
        m = load(W06 / "manifest.json")
        rights = load(W06 / "licence-verification.json")
        require(m["year"] == 2026 and m["licence"] == "CC0 1.0" and rights["verified"], "Marker identity")
        path = W06 / "fields-laea.json.gz"
        doc = verified(path, m["assets"][path.name])
        require(doc["crs"] == CRS and len(doc["features"]) == m["stagedFeatures"], "Marker geometry identity")
        require(all(abs(a-b) < 1e-5 for a,b in zip(doc["bounds"], bounds(REGIONS[pilot]))), "Marker bounds")
        return [(f["id"], "field", "Marker:Marker_2026", shape(f["geometry"]),
                 {"cropCode": f["cropCode"], "year": 2026}) for f in doc["features"]], {
            "publisher": m["source"], "licence": m["licence"], "licenceUrl": m["licenceUrl"],
            "attribution": m["attribution"], "year": 2026, "acquiredUTC": m["acquiredUTC"],
            "sourceUrl": m["catalogue"], "inputSha256": m["assets"][path.name]["sha256"]}
    m = load(W02 / pilot / "coverage.json")
    source = load(W02 / "sources.json")
    spec = next(s for s in m["outputs"] if s["file"] == "land-cover-polygon.geojson.gz")
    require(m["projection"] == CRS and m["boundsMapKm"] == REGIONS[pilot]["bounds"], "N50 grid mismatch")
    require(spec in source["outputs"][pilot], "N50 source manifest mismatch")
    doc = verified(W02 / pilot / spec["file"], spec)
    require(len(doc["features"]) == spec["features"], "N50 feature count mismatch")
    require(Counter(f["properties"]["sourceClass"] for f in doc["features"]) == spec["classes"], "N50 class count mismatch")
    rows = []
    for f in doc["features"]:
        p = f["properties"]
        cls = p["sourceClass"]
        if cls not in KINDS:
            continue
        raw = p["sourceProperties"]
        attrs = {k: raw[k] for k in ("datafangstdato", "oppdateringsdato") if raw.get(k) is not None}
        rows.append((f["id"], KINDS[cls], cls, make_valid(transform(FORWARD, shape(f["geometry"]))), attrs))
    return rows, {"publisher": source["source"], "licence": source["licence"], "licenceUrl": source["licenceUrl"],
        "attribution": "Kartverket N50 Kartdata, CC BY 4.0; clipped, projected and tiled.",
        "sourceReference": source["sourceReference"], "archives": source["archives"],
        "inputSha256": spec["sha256"]}


def water_geometry(pilot, water_dir=D04):
    if pilot == "herning":
        # No authoritative dry-land inference from Danish fallback. Runtime uses shared surface classification.
        return None
    root = water_dir / pilot
    meta = load(root / "finalization.json")["layers"]["water-area"]
    doc = verified(root / meta["file"], meta)
    return union_all([make_valid(transform(FORWARD, shape(f["geometry"]))) for f in doc["features"]])


def pack(obj):
    raw = json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
    return gzip.compress(raw, compresslevel=6, mtime=0), len(raw)


def compile_pilot(pilot, *, load_rows=source_rows, output=OUT, water_dir=D04):
    region = REGIONS[pilot]
    extent = box(*bounds(region))
    left, bottom, right, top = extent.bounds
    nx, ny = round((right-left)/SIZE), round((top-bottom)/SIZE)
    tx, ty = (round(v/SPAN_KM) for v in region["bounds"][:2])
    require(math.isclose(nx*SIZE,right-left,abs_tol=1e-5) and math.isclose(ny*SIZE,top-bottom,abs_tol=1e-5), "Grid mismatch")
    rows, source = load_rows(pilot)
    water = water_geometry(pilot, water_dir)
    # A tiny conservative shore margin avoids shared-edge and GEOS overlay roundoff.
    water_clip = water.buffer(0.05) if water is not None else None
    # Remove clipped outer edges BEFORE tile splitting. At most 5cm of source edge near pilot perimeter is omitted.
    interior = extent.buffer(-0.05, join_style=2)
    tiles = defaultdict(list)
    counts, source_area, boundary_m, removed_water_m = Counter(), Counter(), Counter(), Counter()
    ids = set()
    for ident, kind, cls, geom, attrs in rows:
        require(ident not in ids and geom.is_valid and not geom.is_empty and extent.buffer(0.05).covers(geom),
                f"Invalid or duplicate source geometry {ident}")
        ids.add(ident)
        counts[cls] += 1
        source_area[cls] += geom.area
        line = geom.boundary.intersection(interior)
        before = line.length
        if water is not None:
            line = line.difference(water_clip)
        removed_water_m[cls] += max(0, before-line.length)
        boundary_m[cls] += line.length
        total = 0
        for seg in parts(line, "LineString"):
            a,b,c,d = seg.bounds
            clamp = lambda n, lim: min(lim-1,max(0,math.floor(n/SIZE)))
            for y in range(clamp(top-d,ny),clamp(top-b,ny)+1):
                for x in range(clamp(a-left,nx),clamp(c-left,nx)+1):
                    l,t = left+x*SIZE,top-y*SIZE
                    r,bb = l+SIZE,t-SIZE
                    g = seg.intersection(box(l,bb,r,t))
                    if x+1 < nx:
                        g = g.difference(LineString([(r,bb),(r,t)]))
                    if y+1 < ny:
                        g = g.difference(LineString([(l,bb),(r,bb)]))
                    for part in parts(g,"LineString"):
                        require(part.is_valid and part.length > 0, "Invalid line")
                        total += part.length
                        tiles[x,y].append(dict(id=ident, kind=kind, sourceClass=cls, attrs=attrs, geometry=mapping(part)))
        require(math.isclose(total,line.length,rel_tol=1e-8,abs_tol=1e-3), f"Tile seam lost/duplicated boundary: {ident}")
    records=[]
    for y in range(ny):
        for x in range(nx):
            key=f"0-{tx+x}-{ty+y}"
            features=sorted(tiles[x,y],key=lambda f:(f["id"],f["geometry"]["coordinates"]))
            for i,f in enumerate(features):
                f["part"]=i
            payload, raw_bytes=pack(dict(version=1,key=key,features=features))
            require(len(payload)<=2*1024*1024 and raw_bytes<=16*1024*1024, f"Oversized landscape tile {key}")
            sha=hashlib.sha256(payload).hexdigest()
            path=output/"tiles"/f"{key}-{sha[:12]}.bin"
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(payload)
            decoded=load_bytes(path)
            require(decoded["key"]==key and len(decoded["features"])==len(features), "Readback identity")
            l,t=left+x*SIZE,top-y*SIZE
            tilebox=box(l,t-SIZE,l+SIZE,t)
            for f in decoded["features"]:
                g=shape(f["geometry"])
                require(g.is_valid and tilebox.buffer(1e-6).covers(g), "Readback outside tile")
                require(water is None or g.intersection(water).length < 1e-5, f"Readback water overlap: {key} {f['id']}")
            records.append(dict(level=0,x=tx+x,y=ty+y,key=key,path="tiles/"+path.name,bytes=len(payload),
                rawBytes=raw_bytes,sha256=sha,features=len(features),
                vertices=sum(len(f["geometry"]["coordinates"]) for f in features),pilot=pilot))
    return dict(id=pilot,bounds=region["bounds"],source=source,sourceClassCounts=dict(counts),
        sourceAreaM2=dict(source_area),boundaryLengthM=dict(boundary_m),waterExcludedLengthM=dict(removed_water_m),
        waterExclusion="D04 N50 water polygon subtraction with 5 cm margin plus runtime land guard" if water is not None else
        "Runtime shared surface land guard; no official Danish water coverage claimed",
        tileCount=len(records),tileBytes=sum(t["bytes"] for t in records),
        maxTileBytes=max(t["bytes"] for t in records)),records


def load_bytes(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def main():
    terrain=load(ROOT/"web/terrain/index.json")
    require(terrain["tileSpanKm"]==SPAN_KM,"Terrain grid changed")
    reports, tiles=[],[]
    for pilot in PILOTS:
        report, records=compile_pilot(pilot)
        reports.append(report)
        tiles.extend(records)
    require(len({t["key"] for t in tiles})==len(tiles),"Overlapping pilot tile IDs")
    doc=dict(version=1,projection=terrain["projection"],tileSpanKm=SPAN_KM,source="W02 N50 and W06 Marker",
        regions=reports,tiles=tiles,representation="Source polygon boundary lines only; no material reclassification")
    save_json(OUT/"index.json",doc)
    print(json.dumps({"regions":reports,"tileCount":len(tiles),"tileBytes":sum(t["bytes"] for t in tiles)},ensure_ascii=False))


if __name__=="__main__":
    main()
