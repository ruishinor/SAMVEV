"""W06 bounded Marker 2026 acquisition; no runtime or WorldCover writes."""
import argparse
import datetime
import gzip
import hashlib
import json
import math
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET

import numpy as np
import rasterio
from rasterio.features import rasterize
from rasterio.warp import transform_bounds
from pyproj import Transformer
from shapely import make_valid, normalize, union_all
from shapely.geometry import box, shape, mapping, MultiPolygon
from shapely.ops import transform
from shapely.strtree import STRtree
import d05_landcover as d

REGION = d.REGIONS["herning"]
ENDPOINT = d.SOURCES["dk-marker"]["endpoint"]
YEAR = 2026
LAYER = f"Marker:Marker_{YEAR}"
CRS = "EPSG:25832"
CATALOGUE = "https://arealdata.miljoeportal.dk/datasets/urn:dmp:ds:marker-2026"
MAX_BYTES = 32 * 1024 * 1024
MAX_FEATURES = 20000
OUT = d.ROOT / "data/prepared/w06/herning"
WC = d.ROOT / "data/prepared/d05/herning/worldcover-10m.tif"
def sha(data): return hashlib.sha256(data).hexdigest()
def require(ok, message):
    if not ok: raise ValueError(message)
def request(url, limit=MAX_BYTES):
    with urlopen(Request(url, headers={"User-Agent":"NordicCiv-W06/1.0"}), timeout=45) as r:
        raw = r.read(limit + 1)
        require(len(raw) <= limit, "Response exceeds byte cap")
        return raw, {"url":url,"status":r.status,"bytes":len(raw),"sha256":sha(raw),
                     "etag":r.headers.get("ETag"),"lastModified":r.headers.get("Last-Modified"),
                     "contentType":r.headers.get("Content-Type")}
def wfs(**p):
    return ENDPOINT + "?" + urlencode(dict(service="WFS",version="2.0.0",**p))
def polygons(g):
    if g.geom_type == "Polygon": return [g] if g.area > 0 else []
    return [p for part in getattr(g,"geoms",[]) for p in polygons(part)]
def pack(path, obj):
    raw = json.dumps(obj, ensure_ascii=False, separators=(",",":"), allow_nan=False).encode()
    data = gzip.compress(raw, compresslevel=9, mtime=0)
    path.write_bytes(data)
    return {"bytes":len(data),"uncompressedBytes":len(raw),"sha256":sha(data)}
def acquire(report):
    schema, rec = request(wfs(request="DescribeFeatureType",typeNames=LAYER), 1_000_000)
    report["schemaResponse"] = rec
    elements = ET.fromstring(schema).findall(".//{http://www.w3.org/2001/XMLSchema}element")
    geom = [e.get("name") for e in elements if any(t in e.get("type","").lower() for t in ("polygon","surface","geometry"))]
    crops = [e.get("name") for e in elements if e.get("name","").lower()=="afgkode"]
    require(len(geom)==1 and len(crops)==1, "Unexpected geometry or crop-code schema")
    report["schema"] = {"geometry":geom[0],"cropCode":crops[0]}
    bbox = transform_bounds(d.CRS,CRS,*d.bounds(REGION),densify_pts=41)
    params = dict(typeNames=LAYER,bbox=",".join(map(str,bbox))+","+CRS,srsName=CRS)
    report["queryBounds25832"] = list(bbox)
    hits, rec = request(wfs(request="GetFeature",resultType="hits",**params),1_000_000)
    report["hitsResponse"] = rec
    count = int(ET.fromstring(hits).get("numberMatched","-1"))
    report["matched"] = count
    require(0 < count <= MAX_FEATURES,"Missing or excessive WFS hit count")
    raw, rec = request(wfs(request="GetFeature",count=count,propertyName=",".join(geom+crops),
                           outputFormat="application/json",**params))
    report["featureResponse"] = rec
    doc = json.loads(raw)
    require(doc.get("type")=="FeatureCollection" and len(doc.get("features",[]))==count,"Incomplete response")
    require("25832" in str(doc.get("crs",{})), "Projected source CRS not confirmed")
    clean = []
    for f in doc["features"]:
        props = f.get("properties") or {}
        require(set(props) <= set(crops),"Unexpected response attributes; refusing publication")
        code = props.get(crops[0])
        require(code is None or (type(code) is int) or (isinstance(code,str) and code.isdecimal()),"Unexpected crop code")
        require(f.get("geometry",{}).get("type") in ("Polygon","MultiPolygon"),"Unexpected geometry")
        clean.append({"geometry":f["geometry"],"cropCode":int(code) if code is not None else None})
    report["sourceFeatureCount"] = len(clean)
    return clean

def process(clean, report, out):
    clip = box(*d.bounds(REGION))
    fwd = Transformer.from_crs(CRS,d.CRS,always_xy=True)
    inv = Transformer.from_crs(d.CRS,CRS,always_xy=True)
    geoms, records = [], []
    invalid = clipped = outside = 0
    repair_delta = max_roundtrip = 0.0
    ids=set()
    for f in clean:
        g=shape(f["geometry"])
        require(not g.is_empty and all(math.isfinite(x) for x in g.bounds),"Empty/nonfinite source")
        p=transform(fwd.transform,g)
        for x,y in [(g.bounds[0],g.bounds[1]),(g.bounds[2],g.bounds[3])]:
            xx,yy=inv.transform(*fwd.transform(x,y))
            max_roundtrip=max(max_roundtrip,math.hypot(xx-x,yy-y))
        if not p.is_valid:
            invalid += 1
            fixed=make_valid(p)
            repair_delta += abs(sum(z.area for z in polygons(fixed))-p.area)
            p=fixed
        parts=polygons(p.intersection(clip))
        if not parts:
            outside += 1
            continue
        q=parts[0] if len(parts)==1 else MultiPolygon(parts)
        require(q.is_valid and clip.covers(q),"Invalid or outside clipped geometry")
        clipped += int(not clip.covers(p))
        ident=sha(normalize(g).wkb)
        require(ident not in ids,"Duplicate source geometry; investigate before staging")
        ids.add(ident)
        # Tile references are not geometry cuts. Store one polygon, preserve holes.
        x0,y0,x1,y1=q.bounds
        mx0=x0/1000-d.PROJ["x0_km"]; mx1=x1/1000-d.PROJ["x0_km"]
        my0=d.PROJ["y1_km"]-y1/1000; my1=d.PROJ["y1_km"]-y0/1000
        span=d.MANIFEST["tileSpanKm"]
        tiles=[[x,y] for x in range(math.floor((mx0+1e-9)/span),math.floor((mx1-1e-9)/span)+1)
                     for y in range(math.floor((my0+1e-9)/span),math.floor((my1-1e-9)/span)+1)]
        geoms.append(q)
        records.append({"id":ident,"cropCode":f["cropCode"],"geometry":mapping(q),"tileXY":tiles})
    require(geoms and max_roundtrip<0.01,"No polygons or CRS round-trip error exceeds 1cm")
    union=union_all(geoms)
    require(union.is_valid and clip.covers(union),"Invalid union")
    tree=STRtree(geoms)
    overlap_pairs=0
    for i,g in enumerate(geoms):
        for j in tree.query(g,predicate="intersects"):
            if j>i and g.intersection(geoms[j]).area>0.01: overlap_pairs+=1
    meta=json.loads(WC.with_suffix(".json").read_text())
    require(d.digest(WC)==meta["sha256"] and meta["source"]["year"]==2021,"Existing WorldCover identity mismatch")
    expected,gridshape=d.grid(REGION,10)
    with rasterio.open(WC) as ds:
        require(ds.crs==rasterio.crs.CRS.from_string(d.CRS) and ds.shape==gridshape and ds.transform.almost_equals(expected,precision=1e-7),"WorldCover grid mismatch")
        arr=ds.read(1)
    mask=rasterize([(union,1)],out_shape=gridshape,transform=expected,dtype="uint8").astype(bool)
    crop=arr==40
    require(int(crop.sum())==meta["codeCounts"]["40"] and not (arr==255).any(),"WorldCover counts mismatch")
    classes={str(int(k)):int(v) for k,v in zip(*np.unique(arr[mask],return_counts=True))}
    report.update({"stagedFeatures":len(records),"outsideOrBoundaryOnly":outside,"clippedFeatures":clipped,
                   "invalidProjectedInputs":invalid,"repairAbsoluteAreaDeltaM2":repair_delta,
                   "maxCoordinateRoundtripM":max_roundtrip,"unionAreaM2":union.area,
                   "pilotAreaM2":clip.area,"fieldFraction":union.area/clip.area,
                   "sumAreaM2":sum(g.area for g in geoms),"overlapExcessAreaM2":max(0,sum(g.area for g in geoms)-union.area),
                   "overlapPairsOver0_01M2":overlap_pairs,"worldcoverSha256":meta["sha256"],
                   "fieldPixelCount":int(mask.sum()),"croplandPixelCount":int(crop.sum()),
                   "bothPixelCount":int((mask&crop).sum()),"fieldNotCroplandPixelCount":int((mask&~crop).sum()),
                   "croplandNotFieldPixelCount":int((crop&~mask).sum()),"worldcoverClassesWithinFields":classes,
                   "comparisonMethod":"10 m pixel-centre rasterization; 2026 declared fields versus 2021 observed land cover; not accuracy assessment"})
    records.sort(key=lambda r:r["id"])
    report["assets"]={
        "fields-laea.json.gz":pack(out/"fields-laea.json.gz",{"format":"NordicCiv-W06-staging-1","crs":d.CRS,"bounds":list(clip.bounds),"features":records}),
        "source-sanitized.json.gz":pack(out/"source-sanitized.json.gz",{"crs":CRS,"year":YEAR,"features":clean})}
    # Read the serialized staging data back and check it, not just the in-memory geometry.
    readback=json.loads(gzip.decompress((out/"fields-laea.json.gz").read_bytes()))
    require(len(readback["features"])==len(records),"Serialized count mismatch")
    for f in readback["features"]:
        q=shape(f["geometry"])
        require(q.is_valid and clip.covers(q) and q.area>0,"Serialized geometry invalid")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,default=OUT)
    p.add_argument("--offline",type=Path,help="Previously sanitized source cache")
    a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    report={"source":"SGAV / LandbrugsGIS Marker","layer":LAYER,"year":YEAR,
            "acquiredUTC":datetime.datetime.now(datetime.timezone.utc).isoformat(),"boundsMapKm":REGION["bounds"],
            "sourceCRS":CRS,"outputCRS":d.CRS,"catalogue":CATALOGUE,
            "licence":"CC0 reported by openlanddata for WFS; exact 2026 official record not yet directly verified",
            "redistribution":"Hold until official layer-specific licence confirmed","sourceMeaning":"Declared agricultural fields, not ownership or cadastral parcels",
            "cropCodeMeaning":"Declared crop or land-use code for application year; not interpreted across years"}
    try:
        if a.offline:
            require(a.offline.stat().st_size<=MAX_BYTES,"Cache exceeds cap")
            with gzip.open(a.offline,"rb") as f: raw=f.read(MAX_BYTES+1)
            require(len(raw)<=MAX_BYTES,"Inflated cache exceeds cap")
            doc=json.loads(raw)
            require(doc["crs"]==CRS and doc["year"]==YEAR,"Cache identity mismatch")
            clean=doc["features"]
            require(0<len(clean)<=MAX_FEATURES,"Cache count invalid")
            report["offlineCacheSha256"]=d.digest(a.offline)
        else:
            clean=acquire(report)
        process(clean,report,a.out)
        report["status"]="processed"
    except Exception as e:
        report["status"]="blocked"
        report["error"]=f"{type(e).__name__}: {str(e)[:300]}"
        raise
    finally:
        d.save_json(a.out/"manifest.json",report)
        print(json.dumps(report,ensure_ascii=False))
if __name__=="__main__":
    main()
