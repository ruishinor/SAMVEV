"""Compile exact retained D10 raster observations to bounded browser-ready packets.

This is an offline preparation stage. It does not promote unverified coastal
samples to land or replace the primary grid. Original class codes and
elevation samples are retained; flags identify disagreement or missing data.
"""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import numpy as np
import rasterio
from tools.d10_verify_overview import EXPECTED_MANIFEST
from tools.d04_coastal_flags import flags

ROOT=Path(__file__).resolve().parents[1]
OVERVIEW=ROOT/"data/prepared/d10/environment-overview"
PILOTS=ROOT/"data/prepared/d10/acquired/rasters"
CAP=8*1024*1024

def sha(raw): return hashlib.sha256(raw).hexdigest()
def canonical(value): return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")
def encode(a,dtype): return base64.b64encode(np.asarray(a,dtype=dtype).tobytes(order="C")).decode("ascii")
def read(folder,rec):
    file=folder/rec["file"]
    raw=file.read_bytes()
    if sha(raw)!=rec["sha256"] or ("bytes" in rec and len(raw)!=rec["bytes"]):
        raise ValueError(f"Source checksum/length mismatch: {file}")
    with rasterio.open(file) as src:
        return src.read(1),(src.crs,src.transform,src.shape),src.nodata

def packet(region,folder,projection,*,pilot=False):
    r=region
    rec=r["sources"] if pilot else r["layers"]
    mask,mg,_=read(folder,r["mask"])
    elev,eg,en=read(folder,rec["elevation"])
    cover,cg,cn=read(folder,rec["land_cover"])
    if mg!=eg or mg!=cg or list(mg[2])!=r["shape"]:
        raise ValueError("Grid alignment differs")
    if not np.isin(mask,[0,1]).all():
        raise ValueError("Unexpected mask")
    spacing=0.12 if pilot else r["spacing_km"]
    l,t,rr,b=r["bounds_map_km"]
    tr=mg[1]
    expected=(spacing*1000,0,(projection["x0_km"]+l)*1000,0,-spacing*1000,(projection["y1_km"]-t)*1000)
    if not np.allclose(tuple(tr)[:6],expected,rtol=0,atol=1e-5):
        raise ValueError("Unexpected map coordinate frame")
    if not np.allclose([rr-l,b-t],[mask.shape[1]*spacing,mask.shape[0]*spacing],rtol=0,atol=1e-6):
        raise ValueError("Bounds/shape mismatch")
    if not mg[0].equals(rasterio.crs.CRS.from_user_input(projection["proj4"].replace("+units=km","+units=m"))):
        raise ValueError("Projection differs")
    if pilot:
        # Source DSM is quarter-metre integer samples, preserve raw codes.
        flag_cover=np.where(cover==80,210,np.where(cover==cn,0,cover)).astype("uint8")
        qa=flags(mask,elev,flag_cover,en,0)
        unit=rec["elevation"]["unit_m"]
        codebook=rec["land_cover"]["source"]["codes"]
    else:
        qa=flags(mask,elev,cover,en,cn)
        unit=1
        codebook=None
    if int((mask==1).sum())!=r["land_cells"]:
        raise ValueError("Mask count differs")
    if not np.isfinite(elev).all():
        raise ValueError("Nonfinite source samples")
    if pilot and not np.isin(cover[mask==1],list(map(int,codebook))+[cn]).all():
        raise ValueError("Unknown WorldCover class")
    dtype="<i2" if pilot else "<f4"
    counts={str(int(k)):int(n) for k,n in zip(*np.unique(qa,return_counts=True))}
    return {"version":1,"entity_id":r["entity_id"],"id":r.get("id",r["entity_id"].split(":")[1]),
      "kind":"pilot" if pilot else "overview","projection":projection,"bounds_map_km":r["bounds_map_km"],
      "shape":r["shape"],"spacing_km":spacing,"source_hashes":{k:v["sha256"] for k,v in
        {"mask":r["mask"],"elevation":rec["elevation"],"land_cover":rec["land_cover"]}.items()},
      "elevation":{"dtype":dtype,"unit_m":unit,"nodata":en,"values":encode(elev,dtype)},
      "land_cover":{"dtype":"u1","scheme":"WorldCover-2021" if pilot else "CCI-2020","nodata":cn,"values":encode(cover,"u1")},
      "mask":{"dtype":"u1","values":encode(mask,"u1")},
      "flags":{"dtype":"u1","values":encode(qa,"u1"),"counts":counts,
        "meaning":{"0":"unflagged, not proof of dry land","1":"source water class","2":"negative source height","4":"missing elevation","8":"missing cover","255":"outside generalized mask"}},
      "limitations":"Observations and disagreement flags, not a corrected land/sea mask; no interpolation, inferred geology or terrain approval."}

def build(out):
    out.mkdir(parents=True,exist_ok=True)
    sources=[]
    packets=[]
    for folder,pilot in ((OVERVIEW,False),(PILOTS,True)):
        raw=(folder/"manifest.json").read_bytes()
        if not pilot and sha(raw)!=EXPECTED_MANIFEST: raise ValueError("Unrecognized overview acquisition")
        m=json.loads(raw)
        sources.append({"kind":"pilot" if pilot else "overview","sha256":sha(raw),
          "path":str(folder.relative_to(ROOT)/"manifest.json"),"sources":m.get("sources",{})})
        for r in m["regions"]:
            rid=r["id"] if pilot else r["entity_id"].split(":")[1]
            doc=packet(r,folder/rid,m["projection"],pilot=pilot)
            if not pilot:
                doc["land_cover"]["codes"]=m["sources"]["land_cover"]["codes"]
            else:
                doc["land_cover"]["codes"]=r["sources"]["land_cover"]["source"]["codes"]
            raw=canonical(doc)
            packed=gzip.compress(raw,compresslevel=6,mtime=0)
            if len(raw)>CAP or len(packed)>CAP:
                raise ValueError("Packet cap exceeded")
            path=out/(doc["kind"]+"-"+rid+".bin")
            path.write_bytes(packed)
            if json.loads(gzip.decompress(path.read_bytes()))!=doc: raise ValueError("Packet readback differs")
            packets.append({"id":doc["id"],"kind":doc["kind"],"entity_id":doc["entity_id"],
              "bounds_map_km":doc["bounds_map_km"],"shape":doc["shape"],"spacing_km":doc["spacing_km"],
              "file":path.name,"bytes":len(packed),"decoded_bytes":len(raw),"sha256":sha(packed),
              "flag_counts":doc["flags"]["counts"]})
    index={"version":1,"status":"offline-runtime-candidate","sources":sources,"packets":packets,
      "limitations":"Mask disagreements are preserved, not silently classified. Corrected Nuuk mask is a separate dependency; no use as terrain surface yet."}
    (out/"index.json").write_bytes(canonical(index)+b"\n")
    print(json.dumps(index,ensure_ascii=False,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    build(p.parse_args().out)
