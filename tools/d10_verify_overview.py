"""Verify and retain the exact D10 acquisition artifact without source downloads."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import rasterio

EXPECTED_MANIFEST = "de2f647d363df4dc8c13eca10d93397dba452fc410177b22d76c61836f17afb3"

def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()

def verify(root):
    if digest(root/"manifest.json") != EXPECTED_MANIFEST:
        raise ValueError("Unexpected acquisition manifest")
    m=json.loads((root/"manifest.json").read_text())
    def check(path, rec):
        if digest(path)!=rec["sha256"] or path.stat().st_size!=rec["bytes"]:
            raise ValueError(f"Artifact mismatch: {path}")
    rows=[]
    for r in m["regions"]:
        d=root/r["entity_id"].split(":")[1]
        arrays={}; frames=[]
        for k in ("land-mask","elevation","land_cover"):
            rec=r["mask"] if k=="land-mask" else r["layers"][k]
            path=d/(k+".tif")
            check(path,rec)
            with rasterio.open(path) as src:
                arrays[k]=src.read(1); frames.append((src.crs,src.transform,src.shape))
        if len(set(frames))!=1: raise ValueError("Grid mismatch")
        a=arrays["land-mask"]; e=arrays["elevation"]; c=arrays["land_cover"]; land=a==1
        if not np.isin(a,[0,1]).all() or land.sum()!=r["land_cells"] or not np.isfinite(e[land]).all() or (e[land]==-99999).any() or (e[~land]!=-99999).any() or (c[land]==0).any() or (c[~land]!=0).any():
            raise ValueError("Mask or NoData mismatch")
        if not np.isin(c[land],list(map(int,m["sources"]["land_cover"]["codes"]))).all():
            raise ValueError("Unknown class")
        for key,name in [("elevation","etopo-window.nc"),("land_cover","cci-window.tif")]:
            check(d/name,r["layers"][key]["source_window"])
        rows.append({"entity_id":r["entity_id"],"land_cells":int(land.sum()),"water_class_inside_mask":int((land & (c==210)).sum()),"negative_elevation_inside_mask":int((land & (e<0)).sum()),"both":int((land & (c==210) & (e<0)).sum()),"permanent_snow_and_ice_class":int((land & (c==220)).sum())})
    geom=m["sources"]["geometry"]; check(root/geom["file"],geom)
    report={"schema_version":1,"acquisition_run_id":46213008418,"artifact_id":15290263432,"manifest_sha256":EXPECTED_MANIFEST,"status":"structurally_valid_staging_not_runtime_approved","regions":rows,"limitations":["Generalized coastline mismatch permits marine elevations and water inside land mask. Preserve observations; do not treat them as terrestrial heights.","Natural Earth 50m clipping has zero inland water features in all four territories and no glaciated features in Jan Mayen. These are source gaps.","CCI class 220 combines permanent snow and ice and does not distinguish glacier outlines. CCI class 200 does not identify exposed rock. Tundra, seasonal snow and sea ice require separate source products."]}
    (root/"quality-review.json").write_text(json.dumps(report,indent=2)+"\n")
    print(json.dumps(report,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);verify(p.parse_args().root)
