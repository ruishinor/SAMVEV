"""W04: compile verified W02 N50 geometry into bounded infrastructure staging tiles."""
import argparse
import gzip
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path

from pyproj import Transformer
from shapely import make_valid
from shapely.geometry import box, mapping, shape, LineString
from shapely.ops import transform

from d05_landcover import ROOT, REGIONS, CRS, bounds, digest, save_json
from d04_water_prep import parts
from surface_tiles import SPAN_KM

PILOT = "oslo-lillestrom"
SOURCE = ROOT / "data/prepared/w02/n50"
OUT = ROOT / "data/prepared/w04/n50" / PILOT
INPUT_REV = "918be491374ec6fe521741a4bb7102c3a1abfc67"
SIZE = SPAN_KM * 1000
MEDIUM = {"T": "ground", "L": "elevated", "U": "underground", "B": "enclosed"}
SELECT = {
    "structures-polygon.geojson.gz": {"Bygning": "building-area"},
    "structures-point.geojson.gz": {"Bygning": "building-point"},
    "structures-linestring.geojson.gz": {"Takkant": "roof-edge", "Dam": "dam",
        "Flytebrygge": "floating-pier", "KaiBrygge": "quay", "Pir": "pier"},
    "transport-linestring.geojson.gz": {"Veglenke": "road", "Bane": "rail"},
    "transport-point.geojson.gz": {"Stasjon": "station", "Vegsperring": "road-barrier"},
}
ATTRS = ("medium", "typeveg", "vegkategori", "vegfase", "vegnummer", "motorvegtype",
         "anleggstype", "banestatus", "sporantall", "bygningstype", "vegsperringtype",
         "datafangstdato", "oppdateringsdato")

def load(p):
    return json.loads(p.read_text(encoding="utf-8"))

def pack(obj):
    return gzip.compress(json.dumps(obj, ensure_ascii=False, allow_nan=False,
        separators=(",", ":")).encode("utf-8"), compresslevel=6, mtime=0)

def measure(g):
    return g.area if g.geom_type == "Polygon" else g.length if g.geom_type == "LineString" else 1

def tile_indices(g, extent, nx, ny):
    left, bottom, right, top = extent.bounds
    a,b,c,d = g.bounds
    clamp = lambda n, limit: min(limit-1, max(0, math.floor(n / SIZE)))
    for y in range(clamp(top-d, ny), clamp(top-b, ny)+1):
        for x in range(clamp(a-left, nx), clamp(c-left, nx)+1):
            yield x,y

def tile_parts(g, x, y, extent, nx, ny):
    left, bottom, right, top = extent.bounds
    l,t = left+x*SIZE, top-y*SIZE
    r,b = l+SIZE,t-SIZE
    q = g.intersection(box(l,b,r,t))
    # A line lying exactly on a shared right/bottom edge belongs to its neighbour.
    # Polygon boundaries have zero area; points have one owner from tile_indices.
    if g.geom_type == "LineString":
        if x+1 < nx:
            q = q.difference(LineString([(r,b),(r,t)]))
        if y+1 < ny:
            q = q.difference(LineString([(l,b),(r,b)]))
    return list(parts(q, g.geom_type))

def compile_pilot(out=OUT, *, pilot=PILOT, source_dir=SOURCE, source_revision=INPUT_REV, selection_by_file=SELECT):
    region = REGIONS[pilot]
    extent = box(*bounds(region))
    left,bottom,right,top = extent.bounds
    nx,ny = round((right-left)/SIZE),round((top-bottom)/SIZE)
    tx,ty = (round(v/SPAN_KM) for v in region["bounds"][:2])
    if not (math.isclose(nx*SIZE,right-left,abs_tol=1e-6)
            and math.isclose(ny*SIZE,top-bottom,abs_tol=1e-6)):
        raise ValueError("Pilot not aligned to terrain tiles")
    source = load(source_dir/"sources.json")
    report = load(source_dir/pilot/"coverage.json")
    checked = load(source_dir/"offline-validation.json")["pilots"][pilot]
    if report["outputs"] != source["outputs"][pilot] or report["boundsMapKm"] != region["bounds"] or report["projection"] != CRS:
        raise ValueError("Source manifest or pilot grid changed")
    specs = {s["file"]:s for s in report["outputs"]}
    verified = {s["file"]:s for s in checked["outputs"]}
    forward = Transformer.from_crs("EPSG:4326",CRS,always_xy=True).transform
    tiles = defaultdict(list)
    ids, counts, classes, media, roads, rail, measures, dates = set(),Counter(),Counter(),Counter(),Counter(),Counter(),Counter(),Counter()
    inputs = []
    for filename, selection in selection_by_file.items():
        spec = specs[filename]
        path = source_dir/pilot/filename
        if digest(path) != spec["sha256"] or path.stat().st_size != spec["bytes"] or verified[filename]["sha256"] != spec["sha256"]:
            raise ValueError("Input hash mismatch: "+filename)
        with gzip.open(path,"rt",encoding="utf-8") as f:
            features = json.load(f)["features"]
        if len(features)!=spec["features"] or Counter(f["properties"]["sourceClass"] for f in features)!=spec["classes"]:
            raise ValueError("Source feature counts changed")
        inputs.append({k:spec[k] for k in ("file","features","bytes","sha256")})
        for f in features:
            p = f["properties"]
            cls = p["sourceClass"]
            if cls not in selection:
                continue
            ident = f["id"]
            if ident in ids:
                raise ValueError("Duplicate source-scoped feature ID")
            ids.add(ident)
            raw = p["sourceProperties"]
            role = selection[cls]
            if role=="road" and raw.get("typeveg") in ("bilferje","passasjerferje"):
                role="ferry"
            g0=shape(f["geometry"])
            if not g0.is_valid or g0.is_empty or g0.geom_type!=spec["geometry"]:
                raise ValueError("Invalid source geometry")
            g=make_valid(transform(forward,g0))
            if not extent.buffer(0.05).covers(g):
                raise ValueError("Source outside pilot")
            geom_parts=list(parts(g.intersection(extent),g0.geom_type))
            if not geom_parts:
                raise ValueError("Selected source feature lost")
            counts[role]+=1
            classes[cls]+=1
            attrs={k:raw[k] for k in ATTRS if raw.get(k) is not None}
            medium=MEDIUM.get(raw.get("medium"),"unknown")
            if role in ("road","rail","ferry"):
                media[role+":"+medium]+=1
            if role in ("road","ferry"):
                roads[str(raw.get("typeveg"))]+=1
            if role=="rail":
                rail[str(raw.get("anleggstype"))]+=1
            for key in ("datafangstdato","oppdateringsdato"):
                if raw.get(key):
                    dates[key+":"+str(raw[key])[:10]]+=1
            for gpart in geom_parts:
                expected=measure(gpart)
                total=0
                for x,y in tile_indices(gpart,extent,nx,ny):
                    for part in tile_parts(gpart,x,y,extent,nx,ny):
                        if part.is_empty or not part.is_valid:
                            raise ValueError("Invalid clipped tile geometry")
                        total+=measure(part)
                        # Absolute LAEA metre coordinates; JSON geometry is NOT RFC7946 GeoJSON.
                        tiles[x,y].append(dict(id=ident,kind=role,sourceClass=cls,
                            medium=medium if role in ("road","rail","ferry") else None,
                            attrs=attrs,geometry=mapping(part)))
                if not math.isclose(expected,total,rel_tol=1e-7,abs_tol=1e-4):
                    raise ValueError(f"Tile clipping lost or duplicated geometry: {ident}: {expected} != {total}")
                measures[role]+=expected
    out.mkdir(parents=True,exist_ok=True)
    records=[]
    readback_ids=set()
    fragments=Counter()
    for y in range(ny):
        for x in range(nx):
            rows=tiles[x,y]
            rows.sort(key=lambda r:(r["id"],r["kind"]))
            key=f"0-{tx+x}-{ty+y}"
            l,t=left+x*SIZE,top-y*SIZE
            tilebox=box(l,t-SIZE,l+SIZE,t)
            for i,r in enumerate(rows):
                r["part"]=i
            payload=pack(dict(version=1,key=key,features=rows))
            sha=hashlib.sha256(payload).hexdigest()
            path=out/"tiles"/f"{key}-{sha[:12]}.json.gz"
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(payload)
            if digest(path)!=sha:
                raise ValueError("Tile hash mismatch")
            decoded=json.loads(gzip.decompress(path.read_bytes()))
            if decoded["key"]!=key or len(decoded["features"])!=len(rows):
                raise ValueError("Readback count mismatch")
            for r in decoded["features"]:
                g=shape(r["geometry"])
                if not g.is_valid or g.is_empty or not tilebox.buffer(1e-6).covers(g):
                    raise ValueError("Readback geometry invalid or outside tile")
                readback_ids.add(r["id"])
                fragments[r["kind"]]+=1
            records.append(dict(key=key,x=tx+x,y=ty+y,path="tiles/"+path.name,
                boundsProjectedM=list(tilebox.bounds),features=len(rows),bytes=len(payload),sha256=sha))
    if readback_ids!=ids:
        raise ValueError("Readback source ID mismatch")
    expected=Counter()
    for filename, selection in selection_by_file.items():
        for source_class, role in selection.items():
            expected[role] += specs[filename]["classes"].get(source_class, 0)
    expected["road"]-=counts["ferry"]
    expected["ferry"]=counts["ferry"]
    if counts!=expected:
        raise ValueError("Selected class totals mismatch")
    index=dict(version=1,pilot=pilot,source=source["source"],licence=source["licence"],
        licenceUrl=source["licenceUrl"],attribution="Kartverket N50 Kartdata, CC BY 4.0; clipped, projected and tiled.",
        sourceRevision=source_revision,sourceReference=source["sourceReference"],
        originalReportHashes=source["originalReportHashes"],
        archives=[a for a in source["archives"] if a["file"] in {l["archive"] for l in report["layers"]}],
        inputs=inputs,boundsMapKm=region["bounds"],boundsProjectedM=list(extent.bounds),
        projection=CRS,coordinateUnits="absolute LAEA metres, east/north",tileSpanKm=SPAN_KM,
        coverage="Selected N50 municipal geometry; building/transport completeness not established",
        sourceClassCounts=dict(classes),uniqueSourceParts=dict(counts),tileFragments=dict(fragments),
        transportMedium=dict(media),roadTypes=dict(roads),railTypes=dict(rail),
        measures=dict(measures),measureUnits="polygon m2, line m, point count",
        dateAttributeCounts=dict(dates),tileCount=len(records),tileBytes=sum(r["bytes"] for r in records),
        maxTileBytes=max(r["bytes"] for r in records),tiles=records,
        validation="Verified input hashes, selected class totals, valid bounded tile geometry, per-part measure conservation, readback IDs and tile SHA-256.")
    save_json(out/"index.json",index)
    print(json.dumps({k:index[k] for k in ("uniqueSourceParts","tileFragments","transportMedium","tileCount","tileBytes","maxTileBytes")},ensure_ascii=False))
    return index

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", choices=REGIONS, default=PILOT)
    parser.add_argument("--source-dir", type=Path, default=SOURCE)
    parser.add_argument("--source-revision", help="Revision or archive digest of the validated source")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--roles", nargs="+", choices=sorted({role for roles in SELECT.values() for role in roles.values()}))
    args = parser.parse_args()
    default_source = args.pilot == PILOT and args.source_dir == SOURCE
    if not default_source and (not args.source_revision or args.output is None):
        parser.error("A different source requires --source-revision and --output")
    if (args.roles or args.source_revision) and args.output is None:
        parser.error("A different selection or source revision requires --output")
    roles = set(args.roles) if args.roles else None
    selection = {}
    for filename, classes in SELECT.items():
        selected = {name: role for name, role in classes.items() if roles is None or role in roles}
        if selected:
            selection[filename] = selected
    compile_pilot(args.output or OUT, pilot=args.pilot, source_dir=args.source_dir,
                  source_revision=args.source_revision or INPUT_REV, selection_by_file=selection)


if __name__=="__main__":
    main()
