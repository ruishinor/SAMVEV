"""Bounded Faroe pilot acquisition. Staging only; no runtime changes."""
import datetime as dt
import gzip
import hashlib
import json
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlencode

from shapely.geometry import shape, box, mapping
from shapely.ops import transform
from pyproj import Transformer
import rasterio
from rasterio.warp import reproject, Resampling
from rasterio.transform import from_origin
import numpy as np
from d05_landcover import CRS, PROJ

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/prepared/faroe"
BBOX = (-7.10, 61.95, -6.57, 62.24)
BASE = "https://gis.us.fo/arcgis/rest/services/"
TERMS = "https://www.foroyakort.fo/um-foeroyakort/terms-and-conditions-in-english"
DTM = "https://cdn.foroyakort.fo/geodata/raster/DTM/FO_DTM_2009_10m.tif"
LAYERS = {
    "islands": ("oyggjar/us_oyggjar/MapServer/0", "OBJECTID,feature_id,name,feature_type"),
    "settlements": ("fyrisitingarlig_kort/us_bygdir/MapServer/0", "OBJECTID,stad,island,postnr,size"),
    "buildings": ("bygningar/us_bygningar/FeatureServer/0", "OBJECTID,building_id,name,status,building_type,primary_purpose,construction_year,city,municipality_no,municipality,country_part,collection_type,collection_precision,collection_location"),
    "roads": ("vegir/us_vegir/MapServer/13", "OBJECTID,feature_id,feature_id_OLD,road_type,road_status,road_elevation_type,tunnel,under_construction,street_name,designation,route_no,from_elevation_level,to_elevation_level,travel_direction,city,municipality_no,municipality"),
}
T = Transformer.from_crs("EPSG:4326", CRS, always_xy=True)
# Projected envelope of the geographic selection, aligned to established LAEA grid.
l,b,r,t = T.transform_bounds(*BBOX, densify_pts=41)
span = 3840
x0,y0 = PROJ["x0_km"]*1000, PROJ["y1_km"]*1000
import math
L = x0 + math.floor((l-x0)/span)*span
R = x0 + math.ceil((r-x0)/span)*span
B = y0 + math.floor((b-y0)/span)*span
N = y0 + math.ceil((t-y0)/span)*span

def canonical(x):
    return json.dumps(x, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")

def store(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return {"file": path.name, "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}

def fetch(url, params=None, cap=32*1024*1024):
    request = Request(url, data=urlencode(params).encode() if params else None,
                      headers={"User-Agent": "NordicCiv Faroe bounded pilot (github.com/ruishinor/nordicciv)"})
    with urlopen(request, timeout=90) as response:
        raw = response.read(cap+1)
    if len(raw)>cap:
        raise ValueError("response cap exceeded")
    return raw

def get_json(url, params=None):
    raw = fetch(url, params)
    j = json.loads(raw)
    if "error" in j:
        raise ValueError("ArcGIS query error: " + str(j["error"].get("code")))
    return j, hashlib.sha256(raw).hexdigest()

def acquire_layer(key, spec, stamp):
    service, fieldstr = spec
    url = BASE + service
    meta, meta_hash = get_json(url+"?f=json")
    # Retain only selected fields and coded domains; do not acquire address, owner
    # or internal personnel/comment attributes.
    fields = fieldstr.split(",")
    definitions = [f for f in meta["fields"] if f["name"] in fields]
    if {f["name"] for f in definitions} != set(fields):
        raise ValueError("source field drift")
    common = {"where":"1=1", "geometry":",".join(map(str,BBOX)),
              "geometryType":"esriGeometryEnvelope","inSR":"4326",
              "spatialRel":"esriSpatialRelIntersects"}
    inventory, inv_hash = get_json(url+"/query",dict(common,f="json",returnIdsOnly="true"))
    ids = sorted(inventory["objectIds"])
    if not ids or len(ids)!=len(set(ids)) or len(ids)>30000:
        raise ValueError("empty, duplicate or oversized ID inventory")
    rows, pages, seen = [], [], set()
    invalid = []
    excluded = []
    for i in range(0,len(ids),250):
        batch=ids[i:i+250]
        page, h = get_json(url+"/query",{"f":"geojson","objectIds":",".join(map(str,batch)),
            "outFields":fieldstr,"outSR":"4326","returnGeometry":"true","returnZ":"false","returnM":"false"})
        pages.append(h)
        if page.get("exceededTransferLimit") or page.get("type")!="FeatureCollection":
            raise ValueError("incomplete or unexpected feature page")
        found=set()
        for f in page["features"]:
            p=f["properties"]
            oid=p["OBJECTID"]
            if oid in seen or oid not in batch:
                raise ValueError("duplicate or unexpected source ID")
            seen.add(oid); found.add(oid)
            g=shape(f["geometry"]) if f.get("geometry") else None
            if g is None or g.is_empty or not g.is_valid:
                invalid.append({"objectId":oid,"reason":"missing, empty or invalid geometry","feature":f})
                continue
            if not g.intersects(box(*BBOX)):
                # ArcGIS selects in native projected space; the WGS84 envelope
                # can differ slightly. Preserve the inventory and report exclusions.
                excluded.append(oid)
                continue
            rows.append({"type":"Feature","id":f"us:{key}:{oid}","properties":p,"geometry":mapping(g)})
        if found!=set(batch):
            raise ValueError("source page lost IDs")
    if seen!=set(ids) or len(invalid)>(10 if key=="buildings" else 0) or not rows or len(excluded)>max(20,0.05*len(ids)):
        raise ValueError(f"inventory mismatch, {len(invalid)} invalid geometries, {len(excluded)} outside WGS84 envelope of {len(ids)}")
    rows.sort(key=lambda f:f["id"])
    target=OUT/key
    payload=store(target/"features.geojson.gz",gzip.compress(canonical({"type":"FeatureCollection","features":rows}),mtime=0))
    if len(json.loads(gzip.decompress((target/"features.geojson.gz").read_bytes()))["features"])!=len(rows):
        raise ValueError("readback mismatch")
    rejected=store(target/"rejected.json.gz",gzip.compress(canonical(invalid),mtime=0)) if invalid else None
    report={"source":"Umhvørvisstovan","dataset":meta["name"],"endpoint":url,
        "terms":TERMS,"downloadedUtc":stamp,"bboxWgs84":BBOX,"sourceSpatialReference":meta.get("extent",{}).get("spatialReference"),
        "outputCRS":"EPSG:4326","fields":definitions,"sourceMetadataResponseSha256":meta_hash,
        "inventoryResponseSha256":inv_hash,"pageResponseSha256":pages,
        "queryObjectIds":len(ids),"sourceIds":len(rows),"rejectedInvalidObjectIds":[i["objectId"] for i in invalid],"rejectedPayload":rejected,"excludedOutsideWgs84ObjectIds":sorted(excluded),"payload":payload,"snapshotConsistency":"Live service; ID inventory checked, not transactionally frozen.",
        "coverage":"Intersecting source features; not a complete transport network. Object IDs are layer/snapshot scoped.",
        "replacementCoverage":False}
    store(target/"manifest.json",canonical(report))
    return {"features":len(rows),**payload}

def acquire_dtm(stamp):
    # Published 66 MB input; retain only a bounded aligned 30 m pilot raster.
    import tempfile
    raw=fetch(DTM,cap=85*1024*1024)
    source_sha=hashlib.sha256(raw).hexdigest()
    with tempfile.TemporaryDirectory() as temp:
        path=Path(temp)/"dtm.tif"
        path.write_bytes(raw)
        with rasterio.open(path) as src:
            if src.count!=1 or not src.crs:
                raise ValueError("unexpected DTM format")
            w,h=round((R-L)/30),round((N-B)/30)
            if w*h>4_000_000 or max(w,h)*30>60_000:
                raise ValueError(f"pilot raster exceeds cap: {w} x {h} pixels")
            tr=from_origin(L,N,30,30)
            nodata=-9999.0
            dst=np.full((h,w),nodata,dtype=np.float32)
            reproject(rasterio.band(src,1),dst,src_transform=src.transform,src_crs=src.crs,
                src_nodata=src.nodata,dst_transform=tr,dst_crs=CRS,dst_nodata=nodata,
                resampling=Resampling.bilinear)
            valid=np.isfinite(dst)&(dst!=nodata)
            if not valid.any() or not np.isfinite(dst).all():
                raise ValueError("invalid pilot raster")
            target=OUT/"elevation"/"dtm-30m.tif"
            target.parent.mkdir(parents=True,exist_ok=True)
            with rasterio.open(target,"w",driver="GTiff",width=w,height=h,count=1,dtype="float32",
                               crs=CRS,transform=tr,nodata=nodata,compress="deflate") as out:
                out.write(dst,1)
            report={"source":"Umhvørvisstovan","dataset":"FO_DTM_2009_10m","endpoint":DTM,"terms":TERMS,
                "downloadedUtc":stamp,"sourceBytes":len(raw),"sourceSha256":source_sha,
                "sourceCRS":str(src.crs),"sourceResolution":list(src.res),"sourceNoData":src.nodata,
                "sourceSemantics":"2009 photogrammetric terrain model with ArcticDEM gap fill; vertical datum requires confirmation before runtime.",
                "outputCRS":CRS,"boundsProjectedM":[L,B,R,N],"spacingM":30,"validPixels":int(valid.sum()),
                "minM":float(dst[valid].min()),"maxM":float(dst[valid].max()),"outputNoData":nodata,
                "payload":{"file":target.name,"bytes":target.stat().st_size,"sha256":hashlib.sha256(target.read_bytes()).hexdigest()}}
            with rasterio.open(target) as check:
                if not np.array_equal(check.read(1),dst):
                    raise ValueError("DTM readback mismatch")
            store(target.parent/"manifest.json",canonical(report))
            return report["payload"]

def main():
    import argparse
    parser=argparse.ArgumentParser()
    parser.add_argument("--resume",action="store_true")
    args=parser.parse_args()
    if OUT.exists() and not args.resume:
        raise ValueError("pilot already exists; use --resume for validated existing layers")
    stamp=dt.datetime.now(dt.timezone.utc).isoformat()
    report={"status":"staging-only","bboxWgs84":BBOX,"downloadedUtc":stamp,"layers":{},"blockers":{}}
    for key,fn in [(k,lambda k=k:acquire_layer(k,LAYERS[k],stamp)) for k in LAYERS]+[("elevation",lambda:acquire_dtm(stamp))]:
        try:
            manifest=OUT/key/"manifest.json"
            if args.resume and manifest.exists():
                prior=json.loads(manifest.read_text())
                payload=prior["payload"]
                path=manifest.parent/payload["file"]
                if hashlib.sha256(path.read_bytes()).hexdigest()!=payload["sha256"] or path.stat().st_size!=payload["bytes"]:
                    raise ValueError("prior artifact hash mismatch")
                if key in LAYERS and tuple(prior["bboxWgs84"])!=BBOX:
                    raise ValueError("prior artifact extent mismatch")
                report["layers"][key]={"reused":True, "originalDownloadUtc":prior["downloadedUtc"], **payload}
                if key in LAYERS:
                    report["layers"][key]["features"]=prior["sourceIds"]
            else:
                report["layers"][key]=fn()
        except Exception as exc:
            report["blockers"][key]=f"{type(exc).__name__}: {exc}"
    store(OUT/"acquisition.json",canonical(report))
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if not report["layers"]:
        raise SystemExit("No source layer passed acquisition")

if __name__=="__main__":
    main()
