"""R02 isolated staging. Reuse W04; acquire only bounded Herning OSM if requested."""
import argparse
import collections
import gzip
import hashlib
import importlib.metadata
import json
import math
import mmap
import subprocess
import time
from pathlib import Path
from datetime import datetime, timezone
from urllib.request import Request, urlopen
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

from pyproj import Transformer
from shapely import from_wkb, make_valid
from shapely.geometry import box, mapping, shape
from shapely.ops import transform
from rasterio.warp import transform_bounds

from d05_landcover import ROOT, REGIONS, CRS, bounds, digest, save_json

OUT = ROOT / "data/prepared/r02"
W04 = ROOT / "data/prepared/w04/n50/oslo-lillestrom"
TO_WGS = Transformer.from_crs(CRS, "EPSG:4326", always_xy=True).transform
TO_LAEA = Transformer.from_crs("EPSG:4326", CRS, always_xy=True).transform
OSM_URL = "https://overpass-api.de/api/interpreter"
OSM_MAP_URL = "https://api.openstreetmap.org/api/0.6/map"
OSM_LICENCE = "https://opendatacommons.org/licenses/odbl/1-0/"
OSM_TAGS = {"highway","railway","building","landuse","man_made","bridge",
            "tunnel","layer","covered","crossing","area","type","service","surface"}
AREA_LAND = {"industrial", "residential", "commercial"}
RAIL = {"rail","light_rail","tram","subway","narrow_gauge","monorail","funicular"}
MAX_RESPONSE = 64 * 1024 * 1024

def write_gzip(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(gzip.compress(data, compresslevel=6, mtime=0))

def canonical(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()

def parts(g, allowed):
    if g.is_empty:
        return
    if g.geom_type in allowed:
        yield g
    elif hasattr(g, "geoms"):
        for part in g.geoms:
            yield from parts(part, allowed)

def metadata(path):
    return {"file":path.name, "bytes":path.stat().st_size, "sha256":digest(path)}

EXTENDED_TAGS = {"natural", "water", "waterway", "route", "aeroway", "place", "public_transport", "name"}
PLACE_CLASSES = {"city", "town", "village", "hamlet", "isolated_dwelling", "locality", "suburb"}


def osm_node_role(tags, extended=False):
    if tags.get("highway") == "crossing" or tags.get("railway") in ("crossing", "level_crossing"):
        return "crossing-point"
    if extended:
        if tags.get("place") in PLACE_CLASSES:
            return "named-place"
        if tags.get("railway") == "station" or tags.get("public_transport") == "station":
            return "station-point"
        if tags.get("aeroway") == "aerodrome":
            return "aerodrome-point"
    return None


def osm_role(t, area=False, extended=False):
    if area:
        if t.get("building") not in (None,"no"):
            return "building-area"
        if t.get("landuse") in AREA_LAND:
            return t["landuse"]+"-area"
        if t.get("man_made") in ("pier","quay","bridge") and t.get("area")=="yes":
            return t["man_made"]+"-area"
        if extended and (t.get("natural") == "water" or t.get("waterway") == "riverbank"):
            return "water-area"
        if extended and t.get("aeroway") in ("aerodrome", "apron"):
            return "aeroway-area"
        return None
    if t.get("area")=="yes":
        return None
    if t.get("highway") and t["highway"] not in {"proposed","construction","abandoned","razed","platform","elevator","steps","raceway"}:
        return "road-or-path"
    if t.get("railway") in RAIL:
        return "rail"
    if t.get("man_made") in ("pier","quay","bridge"):
        return t["man_made"]
    if extended:
        if t.get("natural") == "coastline": return "coastline-line"
        if t.get("waterway") in ("river", "stream", "canal"): return "waterway-line"
        if t.get("route") == "ferry": return "ferry-way"
        if t.get("aeroway") in ("runway", "taxiway"): return "aeroway-line"
    return None

def osm_stage(offline=False, pilot="herning", region=None, output_root=None, extended=False,
              feature_group=None, endpoint=OSM_URL, map_api=False):
    import osmium
    region = REGIONS[pilot] if region is None else region
    allowed_tags = OSM_TAGS | EXTENDED_TAGS if extended else OSM_TAGS
    if map_api:
        if endpoint != OSM_MAP_URL or feature_group != "settlement":
            raise ValueError("Map API is restricted to bounded settlement recovery")
        allowed_tags = {"building", "highway", "type", "area", "bridge", "tunnel", "layer"}
    out = (OUT if output_root is None else output_root)/"osm"/pilot
    out.mkdir(parents=True, exist_ok=True)
    extent = box(*bounds(region))
    w,s,e,n = transform_bounds(CRS,"EPSG:4326",*extent.buffer(250).bounds,densify_pts=41)
    bb = ",".join(f"{v:.7f}" for v in (s,w,n,e))
    selectors = ["way[highway]", "way[railway]", "way[building]",
        'relation[building][type=multipolygon]',
        'way[landuse~"^(industrial|residential|commercial)$"]',
        'relation[landuse~"^(industrial|residential|commercial)$"][type=multipolygon]',
        'way[man_made~"^(pier|quay|bridge)$"]',
        'relation[man_made~"^(pier|quay|bridge)$"][type=multipolygon]',
        'node[highway=crossing]', 'node[railway~"^(crossing|level_crossing)$"]']
    if extended:
        selectors += ['way[natural=coastline]', 'way[natural=water]',
            'relation[natural=water][type=multipolygon]', 'way[waterway=riverbank]',
            'relation[waterway=riverbank][type=multipolygon]',
            'way[waterway~"^(river|stream|canal)$"]', 'way[route=ferry]',
            'way[aeroway~"^(runway|taxiway|aerodrome|apron)$"]',
            'node[aeroway=aerodrome]', 'node[railway=station]', 'node[public_transport=station]',
            'node[place~"^(city|town|village|hamlet|isolated_dwelling|locality|suburb)$"]']
    elif pilot != "herning":
        selectors = ["way[building]", "relation[building][type=multipolygon]"]
    if feature_group == "water":
        selectors = [s for s in selectors if "[natural=" in s or "[waterway" in s]
    elif feature_group == "settlement":
        selectors = [s for s in selectors if "[natural=" not in s and "[waterway" not in s]
    elif feature_group is not None:
        raise ValueError("Unknown acquisition feature group")
    query = "[out:xml][timeout:120];("+"".join(f"{x}({bb});" for x in selectors)+");(._;>>;);out body;"
    if map_api:
        if (e-w)*(n-s) > .025:
            raise ValueError("Map API recovery window exceeds .025 square degrees")
        query = urlencode({"bbox": ",".join(f"{v:.7f}" for v in (w,s,e,n))})
    src = out/"source.osm.gz"
    manifest = out/"source.json"
    if offline:
        m = json.loads(manifest.read_text())
        if m["query"]!=query or m["retainedSource"]["sha256"]!=digest(src):
            raise ValueError("Retained source mismatch")
        raw = gzip.decompress(src.read_bytes())
    else:
        if src.exists() or manifest.exists():
            raise ValueError("Source already exists; use --offline")
        headers={"User-Agent":"NordicCiv-R02 bounded geographic staging (github.com/ruishinor/nordicciv)"}
        req = (Request(endpoint+"?"+query, headers=headers) if map_api else
               Request(endpoint, data=urlencode({"data":query}).encode(), headers=headers))
        with urlopen(req,timeout=180) as response:
            raw = response.read(MAX_RESPONSE+1)
        if len(raw)>MAX_RESPONSE:
            raise ValueError("Overpass response exceeds cap")
        root = ET.fromstring(raw)
        if root.tag!="osm" or root.find("remark") is not None:
            raise ValueError("Incomplete or unexpected OSM response")
        if map_api:
            if root.find("bounds") is None or not root.findall("way"):
                raise ValueError("Map API returned no bounded ways")
            stamp = datetime.now(timezone.utc).isoformat()
        else:
            meta = root.find("meta")
            stamp = meta.get("osm_base") if meta is not None else None
            if not stamp:
                raise ValueError("Missing OSM snapshot date")
        original_hash = hashlib.sha256(raw).hexdigest()
        original_size = len(raw)
        # Keep geometry, IDs, relation topology and only relevant tags. No user metadata.
        for el in root:
            if el.tag in ("node","way","relation"):
                for k in list(el.attrib):
                    if k not in {"id","lat","lon"}:
                        del el.attrib[k]
                node_tags = {tag.get("k"): tag.get("v") for tag in el.findall("tag")}
                retain_name = extended and el.tag == "node" and osm_node_role(node_tags, True) in ("named-place", "station-point", "aerodrome-point")
                for tag in list(el.findall("tag")):
                    if tag.get("k") not in allowed_tags or (tag.get("k") == "name" and not retain_name):
                        el.remove(tag)
        raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)
        write_gzip(src,raw)
        m = {"source":"OpenStreetMap contributors","licence":"ODbL 1.0","licenceUrl":OSM_LICENCE,
             "attribution":"© OpenStreetMap contributors","attributionUrl":"https://www.openstreetmap.org/copyright",
             "endpoint":endpoint,"query":query,"snapshot":stamp,"queryBboxSWNE":[s,w,n,e],
             "boundsMapKm":region["bounds"],"boundsProjectedM":list(extent.bounds),"projection":CRS,
             "originalResponseSha256":original_hash,"originalResponseBytes":original_size,
             "retainedSource":metadata(src),"retainedTags":sorted(allowed_tags),
             "coverage":"OSM bbox selection and 250 m projected buffer; objects enclosing the bbox without selected members may be missed; not complete coverage."}
        if map_api:
            m["snapshotBasis"]="UTC retrieval time; map API has no global database timestamp"
            m["queryMethod"]="GET map API bbox; incomplete relation geometry may be omitted"
        save_json(manifest,m)
    xml = out/"source.osm"
    xml.write_bytes(raw)
    factory = osmium.geom.WKBFactory()
    rows=[]; seen=set(); counts=collections.Counter(); rejects=collections.Counter(); repaired=collections.Counter()
    try:
        for obj in osmium.FileProcessor(str(xml)).with_locations().with_areas():
            tags={t.k:t.v for t in obj.tags if t.k in allowed_tags}
            if obj.is_area():
                role=osm_role(tags,True,extended)
                if not role: continue
                oid=f"osm:{'way' if obj.from_way() else 'relation'}:{obj.orig_id()}"
                make=lambda:factory.create_multipolygon(obj)
                allowed={"Polygon"}
            elif obj.is_way():
                role=osm_role(tags,False,extended)
                if not role: continue
                oid=f"osm:way:{obj.id}"
                make=lambda:factory.create_linestring(obj)
                allowed={"LineString"}
            elif obj.is_node() and osm_node_role(tags,extended):
                role=osm_node_role(tags,extended)
                oid=f"osm:node:{obj.id}"
                make=lambda:factory.create_point(obj)
                allowed={"Point"}
            else:
                continue
            if map_api and role not in {"building-area", "road-or-path"}:
                continue
            if map_api and (tags.get("building") in {"construction","proposed","ruins"} or tags.get("bridge") not in (None,"no") or tags.get("tunnel") not in (None,"no") or tags.get("layer") not in (None,"0")):
                continue
            try:
                g=transform(TO_LAEA,from_wkb(make()))
                if not g.is_valid:
                    repaired[role]+=1
                    g=make_valid(g)
                clipped=sorted(parts(g.intersection(extent),allowed),key=lambda p:p.wkb_hex)
            except (RuntimeError,ValueError) as exc:
                rejects[role]+=1
                continue
            for i,p in enumerate(clipped):
                if not p.is_valid or not extent.buffer(1e-6).covers(p):
                    raise ValueError("Invalid clipped OSM geometry")
                ident=f"{oid}:{role}:{i}"
                if ident in seen:
                    raise ValueError("Duplicate OSM geometry part")
                seen.add(ident)
                p2=transform(TO_WGS,p)
                if not p2.is_valid:
                    raise ValueError("Invalid WGS84 output")
                rows.append({"type":"Feature","id":ident,"properties":{"sourceId":oid,"kind":role,**tags},
                             "geometry":mapping(p2)})
                counts[role]+=1
    finally:
        xml.unlink(missing_ok=True)
    if not rows:
        raise ValueError("No OSM features retained")
    rows.sort(key=lambda f:f["id"])
    file=out/"features.geojson.gz"
    write_gzip(file,canonical({"type":"FeatureCollection","features":rows}))
    reread=json.loads(gzip.decompress(file.read_bytes()))["features"]
    if len(reread)!=len(seen) or any(not shape(f["geometry"]).is_valid or not extent.buffer(0.01).covers(transform(TO_LAEA,shape(f["geometry"]))) for f in reread):
        raise ValueError("OSM readback failed")
    save_json(out/"validation.json",{"features":len(rows),"classes":dict(counts),"repaired":dict(repaired),"rejected":dict(rejects),
        "output":metadata(file),"source":metadata(manifest),"pyosmium":importlib.metadata.version("osmium"),
        "status":"partial" if rejects else "validated-selected-features",
        "limitations":"No routing, no bridge deck heights, no coverage claim. Source IDs are OSM element IDs; part suffixes snapshot-specific."})
    print(pilot,"OSM",len(rows),dict(counts),dict(rejects))

def export_w04(out):
    idx=json.loads((W04/"index.json").read_text())
    features=0; ids=set(); vertices=0
    target=out/"w04-input.geojsonseq"
    with target.open("wb") as f:
        for t in idx["tiles"]:
            src=W04/t["path"]
            if digest(src)!=t["sha256"] or src.stat().st_size!=t["bytes"]:
                raise ValueError("W04 input checksum mismatch")
            tile=json.loads(gzip.decompress(src.read_bytes()))
            if tile["key"]!=t["key"] or len(tile["features"])!=t["features"]:
                raise ValueError("W04 counts mismatch")
            for row in tile["features"]:
                g=shape(row["geometry"])
                if not g.is_valid or not box(*t["boundsProjectedM"]).buffer(1e-6).covers(g):
                    raise ValueError("W04 invalid/outside geometry")
                p={"source_id":row["id"],"fragment_id":f'{t["key"]}:{row["part"]}',"kind":row["kind"],
                   "sourceClass":row["sourceClass"],"attrs":canonical(row["attrs"]).decode()}
                if row["medium"] is not None: p["medium"]=row["medium"]
                g=transform(TO_WGS,g)
                f.write(canonical({"type":"Feature","properties":p,"geometry":mapping(g)})+b"\n")
                features+=1; ids.add(row["id"])
    if features!=sum(t["features"] for t in idx["tiles"]) or len(ids)!=sum(idx["uniqueSourceParts"].values()):
        raise ValueError("W04 inventory mismatch")
    return idx,target,features,len(ids)

def count_vertices(coords):
    if not coords: return 0
    if isinstance(coords[0],(int,float)): return 1
    return sum(count_vertices(c) for c in coords)

def inspect_archive(path):
    from pmtiles.reader import all_tiles, Reader
    import mapbox_vector_tile
    per=collections.defaultdict(lambda:{"tiles":0,"compressedBytes":0,"maxTileBytes":0,"fragments":0,"vertices":0,"ids":set()})
    sample={}
    with path.open("rb") as f, mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as mm:
        for (z,x,y),payload in all_tiles(lambda a,b:mm[a:a+b]):
            d=per[z]; d["tiles"]+=1; d["compressedBytes"]+=len(payload); d["maxTileBytes"]=max(d["maxTileBytes"],len(payload))
            data=mapbox_vector_tile.decode(gzip.decompress(payload) if payload[:2]==b"\x1f\x8b" else payload)
            for layer in data.values():
                for feature in layer["features"]:
                    d["fragments"]+=1
                    d["vertices"]+=count_vertices(feature["geometry"]["coordinates"])
                    d["ids"].add(feature["properties"]["fragment_id"])
            if z==16 and (z not in sample or len(payload)>sample[z][0]):
                sample[z]=(len(payload),x,y)
        accesses=[]
        def read(a,b):
            accesses.append((a,b))
            return mm[a:a+b]
        reader=Reader(read)
        _,x,y=sample[16]
        payload=reader.get(16,x,y)
        if payload is None: raise ValueError("PMTiles range readback missing sample")
        request={"z":16,"x":x,"y":y,"reads":len(accesses),"bytesRead":sum(b for a,b in accesses),"payloadBytes":len(payload)}
    for d in per.values():
        d["uniqueInputFragments"]=len(d.pop("ids"))
    return {"file":metadata(path),"zooms":dict(per),"coldLocalRead":request}

def benchmark():
    out=OUT/"benchmark"/"oslo-lillestrom"
    out.mkdir(parents=True,exist_ok=True)
    idx,src,features,ids=export_w04(out)
    base=["tippecanoe","-Z12","-z16","-B12","-r1","--no-feature-limit","--no-tile-size-limit",
          "--no-tiny-polygon-reduction","-l","infrastructure","--attribution","Kartverket N50 Kartdata CC BY 4.0"]
    reports={}
    try:
        for name,extra in (("normal",[]),("no-line-simplification",["--no-line-simplification"])):
            target=out/(name+".pmtiles")
            start=time.monotonic()
            args=base+extra+["-o",str(target),str(src)]
            subprocess.run(args,check=True)
            elapsed=time.monotonic()-start
            reports[name]={"seconds":elapsed,"args":args[1:],"archive":inspect_archive(target)}
        save_json(out/"benchmark.json",{"source":"W04 exact clipped fragments; Kartverket CC BY 4.0",
            "inputIndex":metadata(W04/"index.json"),"inputSequence":metadata(src),"sourceParts":ids,"inputFragments":features,
            "static":{"tiles":idx["tileCount"],"compressedBytes":idx["tileBytes"],"maxTileBytes":idx["maxTileBytes"],
                      "indexBytes":(W04/"index.json").stat().st_size},
            "tippecanoe":subprocess.check_output(["tippecanoe","--version"],stderr=subprocess.STDOUT,text=True).strip(),
            "variants":reports,"limitations":"W04 uses one LAEA level; archive has 5 Web Mercator levels and quantized MVT. Local reads not network latency. Fragment survival is not positional accuracy."})
    finally:
        src.unlink(missing_ok=True)

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("mode",choices=["osm","benchmark"])
    parser.add_argument("--offline",action="store_true")
    parser.add_argument("--pilot",choices=["herning","aurland","oslo-lillestrom"],default="herning")
    args=parser.parse_args()
    if args.mode=="osm": osm_stage(args.offline,args.pilot)
    else: benchmark()
