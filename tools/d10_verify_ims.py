"""Offline integrity and grid validation of retained IMS observations."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import rasterio
from rasterio.transform import from_origin
from pipeline.core.geo import NORDIC_LAEA

EXPECTED_MANIFEST="6cbbb640106add497ec26e7dfaa6f44070c9753a16df637f74e7e938a33aeaef"
DATES={"2023-03-01T00:00:00Z","2023-09-01T00:00:00Z"}
TERRITORIES={"territory:GL","territory:NO-SV","territory:NO-JM","territory:FO"}

def check(path,rec):
    if path.stat().st_size!=rec["bytes"]: raise ValueError(f"Size mismatch: {path}")
    with path.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
    if digest!=rec["sha256"]: raise ValueError(f"Checksum mismatch: {path}")

def verify(root):
    manifest=root/"manifest.json"
    with manifest.open("rb") as f:
        if hashlib.file_digest(f,"sha256").hexdigest()!=EXPECTED_MANIFEST: raise ValueError("Unrecognized source manifest")
    m=json.loads(manifest.read_text())
    p=m["projection"]
    if p["proj4"]!=NORDIC_LAEA or m["legacy_grid"]["cols"]!=173 or m["legacy_grid"]["rows"]!=236: raise ValueError("Grid contract mismatch")
    if {s["valid_utc"] for s in m["snapshots"]}!=DATES: raise ValueError("Date mismatch")
    for s in m["snapshots"]:
        if s["status"]!="prepared" or {r["entity_id"] for r in s["regions"]}!=TERRITORIES: raise ValueError("Incomplete snapshot")
        check(root/"cache"/s["source_file"]["file"],s["source_file"])
        for r in s["regions"]:
            target=root/r["file"];check(target,r)
            l,t,rr,b=r["bounds_map_km"]
            step=m["spacing_km"]*1000
            tr=from_origin((l+p["x0_km"])*1000,(p["y1_km"]-t)*1000,step,step)
            with rasterio.open(target) as ds:
                a=ds.read(1)
                if list(a.shape)!=r["shape"] or ds.transform!=tr or ds.crs!=rasterio.crs.CRS.from_user_input(NORDIC_LAEA.replace("+units=km","+units=m")) or ds.nodata!=0: raise ValueError("Raster alignment mismatch")
                counts={str(int(k)):int(n) for k,n in zip(*np.unique(a,return_counts=True))}
                if counts!=r["class_counts"] or not np.isin(a,[0,1,2,3,4]).all(): raise ValueError("Classification mismatch")
    print("Validated 2 source archives and 8 aligned historical rasters; no source network access.")

if __name__=="__main__":
    a=argparse.ArgumentParser();a.add_argument("root",type=Path);verify(a.parse_args().root)
