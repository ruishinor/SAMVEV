"""Offline D04 coastal agreement diagnostics on aligned D10 overview observations.

Flags are independent source observations, not a replacement land/water classification.
Never changes elevation, original cover classes, territory IDs or runtime data.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np

OUTSIDE=255
WATER=1
NEGATIVE=2
MISSING_ELEVATION=4
MISSING_COVER=8

def flags(mask, elevation, cover, elevation_nodata, cover_nodata):
    if mask.shape != elevation.shape or mask.shape != cover.shape:
        raise ValueError("Different grid shapes")
    if not np.isin(mask,[0,1]).all():
        raise ValueError("Unexpected territory mask code")
    land=mask==1
    missing_e=~np.isfinite(elevation)|(elevation==elevation_nodata)
    missing_c=cover==cover_nodata
    result=np.zeros(mask.shape,np.uint8)
    result[land & ~missing_c & (cover==210)] |= WATER
    result[land & ~missing_e & (elevation<0)] |= NEGATIVE
    result[land & missing_e] |= MISSING_ELEVATION
    result[land & missing_c] |= MISSING_COVER
    result[~land]=OUTSIDE
    return result

def sha(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()

def process(root, out):
    import rasterio
    from tools.d10_verify_overview import EXPECTED_MANIFEST
    if sha(root/"manifest.json")!=EXPECTED_MANIFEST:
        raise ValueError("Unrecognized acquisition manifest")
    m=json.loads((root/"manifest.json").read_text())
    out.mkdir(parents=True,exist_ok=True)
    report={"schema_version":1,"status":"staging_only","source_manifest_sha256":EXPECTED_MANIFEST,
            "projection":m["projection"],"legacy_grid":m["legacy_grid"],
            "flags":{"1":"CCI water body","2":"negative ETOPO surface height","4":"elevation missing","8":"cover missing","255":"outside territory sample mask","0":"no flagged disagreement; not proof of dry land"},"regions":[]}
    for r in m["regions"]:
        rid=r["entity_id"].split(":")[1]; source=root/rid
        recs=[r["mask"],r["layers"]["elevation"],r["layers"]["land_cover"]]
        arrays=[]; grids=[]; nd=[]
        for rec in recs:
            p=source/rec["file"]
            if sha(p)!=rec["sha256"] or p.stat().st_size!=rec["bytes"]: raise ValueError(f"Hash or size mismatch: {p}")
            with rasterio.open(p) as src:
                arrays.append(src.read(1)); grids.append((src.crs,src.transform,src.shape)); nd.append(src.nodata)
        if len(set(grids))!=1: raise ValueError(f"Grid mismatch: {rid}")
        a=flags(*arrays,nd[1],nd[2]); crs,tr,(h,w)=grids[0]
        dst=out/(rid+"-coastal-flags.tif")
        with rasterio.open(dst,"w",driver="GTiff",height=h,width=w,count=1,dtype="uint8",crs=crs,transform=tr,nodata=OUTSIDE,compress="deflate") as src: src.write(a,1)
        with rasterio.open(dst) as src:
            if (src.crs,src.transform,src.shape)!=grids[0] or src.nodata!=OUTSIDE or not np.array_equal(src.read(1),a): raise ValueError("Flag raster roundtrip mismatch")
        counts={str(int(k)):int(n) for k,n in zip(*np.unique(a,return_counts=True))}
        report["regions"].append({"entity_id":r["entity_id"],"file":dst.name,"bytes":dst.stat().st_size,"sha256":sha(dst),"counts":counts,"spacing_km":r["spacing_km"],"bounds_map_km":r["bounds_map_km"]})
    (out/"manifest.json").write_text(json.dumps(report,indent=2)+"\n",encoding="utf-8")
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--input",type=Path,required=True);p.add_argument("--output",type=Path,required=True);a=p.parse_args();process(a.input,a.output)
