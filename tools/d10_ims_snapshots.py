"""Two historical IMS 4 km snapshots: independently loadable snow/sea-ice staging."""
import argparse
import gzip
import hashlib
import json
import math
from datetime import date,timedelta
from pathlib import Path
from urllib.request import Request,urlopen
import numpy as np
from pipeline.core.geo import NORDIC_LAEA

ROOT=Path(__file__).resolve().parents[1]
ARCHIVE="https://noaadata.apps.nsidc.org/NOAA/G02156/GIS/4km/2023/"
VALID_DATES=(date(2023,3,1),date(2023,9,1))
CODES={0:"outside coverage",1:"sea",2:"land without snow",3:"sea ice",4:"snow covered land"}
MAX_DOWNLOAD=16*1024*1024
MAX_UNPACK=80*1024*1024
STEP=4
HALO=100

def sha(p):
    with p.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()

def save(p,data):
    p.write_text(json.dumps(data,indent=2)+"\n",encoding="utf-8")

def acquire(cache,valid):
    # GIS names use creation day, valid at 00 UTC on the following day.
    creation=valid-timedelta(days=1)
    name=f"ims{creation:%Y%j}_4km_GIS_v1.3.tif.gz"
    url=ARCHIVE+name
    path=cache/name; meta=cache/(name+".json")
    if path.exists() or meta.exists():
        rec=json.loads(meta.read_text())
        if rec["url"]!=url or rec["sha256"]!=sha(path) or rec["bytes"]!=path.stat().st_size:
            raise ValueError("Cached source mismatch")
        return path,rec
    with urlopen(Request(url,headers={"User-Agent":"NordicCiv-D10/1.0"}),timeout=60) as response:
        data=response.read(MAX_DOWNLOAD+1)
        if len(data)>MAX_DOWNLOAD: raise ValueError("Compressed source exceeds budget")
        headers={k:response.headers.get(k) for k in ("ETag","Last-Modified","Content-Type")}
    if not data.startswith(b"\x1f\x8b"): raise ValueError("Expected gzip file")
    path.write_bytes(data)
    rec={"url":url,"file":name,"sha256":sha(path),"bytes":path.stat().st_size,"headers":headers,"valid_utc":valid.isoformat()+"T00:00:00Z"}
    save(meta,rec)
    return path,rec

def main(out):
    import rasterio
    from rasterio.io import MemoryFile
    from rasterio.transform import from_origin
    from rasterio.warp import reproject,Resampling
    overview=json.loads((ROOT/"data/prepared/d10/north-atlantic-overview.json").read_text())
    world=json.loads((ROOT/"web/data/world.json").read_text())
    p=overview["projection"]
    if p["proj4"]!=NORDIC_LAEA or any(p[k]!=world["projection"][k] for k in ("proj4","x0_km","y1_km")) or any(overview["legacy_grid"][k]!=world["grid"][k] for k in ("cols","rows","radius")):
        raise ValueError("Existing grid contract changed")
    out.mkdir(parents=True,exist_ok=True)
    cache=out/"cache";cache.mkdir(exist_ok=True)
    m={"schema_version":1,"status":"dated_staging_only","projection":p,"legacy_grid":overview["legacy_grid"],
       "source":{"publisher":"U.S. National Ice Center","archive":"NSIDC NOAA G02156","version":"1.3","doi":"https://doi.org/10.7265/N52R3PMC","catalogue":"https://nsidc.org/data/g02156/versions/1","user_guide":"https://nsidc.org/sites/default/files/g02156-v001-userguide_1_1.pdf","license_note":"US federal government data; cite USNIC/NSIDC G02156 and subset per catalogue. No operational use.","codes":CODES},
       "spacing_km":STEP,"halo_km":HALO,"meaning":"Two historical daily observations, not a climatology. Snow-covered land includes ice-sheet and glacier surfaces; neither snapshot alone identifies seasonal-only snow. Marine sea ice retained outside land masks. Independent territory bounding rectangles can contain other land; no affiliation inference.","snapshots":[]}
    for valid in VALID_DATES:
        record={"valid_utc":valid.isoformat()+"T00:00:00Z","regions":[]}
        m["snapshots"].append(record)
        try:
            path,source=acquire(cache,valid);record["source_file"]=source
            with gzip.open(path,"rb") as f: data=f.read(MAX_UNPACK+1)
            if len(data)>MAX_UNPACK: raise ValueError("Uncompressed source exceeds budget")
            with MemoryFile(data) as mem, mem.open() as src:
                if src.shape!=(6144,6144) or src.count!=1 or src.dtypes[0]!="uint8" or not src.crs or not src.crs.is_projected or not all(3500<=abs(v)<=4500 for v in src.res):
                    raise ValueError("Unexpected IMS source grid")
                native=src.read(1)
                if not np.isin(native,list(CODES)).all(): raise ValueError("Unknown IMS code")
                record["native"]={"crs":src.crs.to_wkt(),"shape":list(src.shape),"spacing_m":list(src.res),"transform":list(src.transform),"class_counts":{str(int(k)):int(v) for k,v in zip(*np.unique(native,return_counts=True))}}
                crs=NORDIC_LAEA.replace("+units=km","+units=m")
                folder=out/valid.isoformat();folder.mkdir(exist_ok=True)
                for item in overview["land"]:
                    l,t,r,b=item["bbox"];l=math.floor((l-HALO)/STEP)*STEP;t=math.floor((t-HALO)/STEP)*STEP;r=math.ceil((r+HALO)/STEP)*STEP;b=math.ceil((b+HALO)/STEP)*STEP
                    w,h=round((r-l)/STEP),round((b-t)/STEP)
                    if not 0<w*h<500000: raise ValueError("Destination pixel budget exceeded")
                    tr=from_origin((l+p["x0_km"])*1000,(p["y1_km"]-t)*1000,STEP*1000,STEP*1000)
                    arr=np.zeros((h,w),np.uint8)
                    reproject(native,arr,src_transform=src.transform,src_crs=src.crs,dst_transform=tr,dst_crs=crs,src_nodata=0,dst_nodata=0,resampling=Resampling.nearest)
                    if not np.isin(arr,list(CODES)).all() or not np.any(arr): raise ValueError("Invalid output coverage")
                    target=folder/(item["entity_id"].split(":")[1]+".tif")
                    with rasterio.open(target,"w",driver="GTiff",height=h,width=w,count=1,dtype="uint8",crs=crs,transform=tr,nodata=0,compress="deflate") as dst: dst.write(arr,1)
                    with rasterio.open(target) as dst:
                        if dst.crs!=rasterio.crs.CRS.from_user_input(crs) or dst.transform!=tr or not np.array_equal(arr,dst.read(1)): raise ValueError("Output readback mismatch")
                    record["regions"].append({"entity_id":item["entity_id"],"file":str(target.relative_to(out)),"shape":[h,w],"bounds_map_km":[l,t,r,b],"bytes":target.stat().st_size,"sha256":sha(target),"class_counts":{str(int(k)):int(v) for k,v in zip(*np.unique(arr,return_counts=True))}})
            record["status"]="prepared"
        except Exception as exc:
            record["status"]="blocked";record["error"]=str(exc)[:600]
        save(out/"manifest.json",m)
        print(json.dumps(record,indent=2),flush=True)
    if not any(s["status"]=="prepared" for s in m["snapshots"]): raise RuntimeError("No historical snow/sea ice snapshot acquired")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",type=Path,required=True);main(p.parse_args().out)
