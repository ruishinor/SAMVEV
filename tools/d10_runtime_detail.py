"""Prepare retained territorial detail and corrected Nuuk mask for the shared map.

Read-only with respect to inputs. Compiles only the four recovered source
groups, preserves OSM identity and semantics, and keeps unclassified or
unavailable groups visible in the manifest. No source acquisition.
"""
import argparse
import base64
import gzip
import hashlib
import json
from pathlib import Path
import numpy as np
import rasterio
from pyproj import CRS, Transformer
from shapely import contains_xy
from shapely.geometry import shape, mapping, box
from shapely.ops import transform
from tools.d10_preserve_detail import OUT as DETAIL, GROUPS, check
from tools.d10_coast_mask import compile_coast
from tools.d10_north_atlantic import ROOT

RASTERS=ROOT/"data/prepared/d10/acquired/rasters"
def digest(raw): return hashlib.sha256(raw).hexdigest()
def canonical(value): return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode("utf-8")
def write(out,name,doc):
    raw=canonical(doc)
    if len(raw)>16*1024*1024: raise ValueError("Expanded packet cap")
    packed=gzip.compress(raw,compresslevel=6,mtime=0)
    if len(packed)>2*1024*1024: raise ValueError("Compressed packet cap")
    path=out/(name+".bin");path.write_bytes(packed)
    if json.loads(gzip.decompress(path.read_bytes()))!=doc: raise ValueError("Packet readback differs")
    return {"file":path.name,"bytes":len(packed),"decoded_bytes":len(raw),"sha256":digest(packed)}
def checked(path,rec):
    raw=path.read_bytes()
    if digest(raw)!=rec["sha256"] or ("bytes" in rec and len(raw)!=rec["bytes"]):
        raise ValueError(f"Source mismatch: {path}")
    return raw

def build(out):
    check()
    out.mkdir(parents=True,exist_ok=True)
    manifest=json.loads((DETAIL/"manifest.json").read_text())
    overview=json.loads((ROOT/"data/prepared/d10/north-atlantic-overview.json").read_text())
    p=overview["projection"]
    crs=CRS.from_user_input(p["proj4"].replace("+units=km","+units=m"))
    forward=Transformer.from_crs("EPSG:4326",crs,always_xy=True).transform
    def to_map(x,y,z=None):
        a,b=forward(x,y)
        return np.asarray(a)/1000-p["x0_km"],p["y1_km"]-np.asarray(b)/1000
    packets=[]
    for group in GROUPS:
        folder=DETAIL/"osm"/group
        source=json.loads((folder/"source.json").read_text())
        validation=json.loads((folder/"validation.json").read_text())
        raw=checked(folder/"features.geojson.gz",validation["output"])
        checked(folder/"source.json",validation["source"])
        features=json.loads(gzip.decompress(raw))["features"]
        if len(features)!=validation["features"] or len({f["id"] for f in features})!=len(features):
            raise ValueError("Feature inventory differs")
        if not crs.equals(CRS.from_user_input(source["projection"]),ignore_axis_order=True):
            raise ValueError("Source projection differs")
        bounds=source["boundsMapKm"]
        extent=box(*bounds).buffer(1e-5)
        rows=[]
        for f in features:
            g=transform(to_map,shape(f["geometry"]))
            if g.is_empty or not g.is_valid or not extent.covers(g):
                raise ValueError(f"Invalid projected geometry: {group} {f['id']}")
            rows.append({"type":"Feature","id":f["id"],"properties":f["properties"],"geometry":mapping(g)})
        doc={"version":1,"group":group,"projection":p,"bounds_map_km":bounds,"source":source,
            "source_sha256":validation["output"]["sha256"],"features":rows,
            "limitations":"Mapped selected features, not routing topology or complete geography. Water-support structures remain distinct."}
        packets.append({"group":group,"features":len(rows),"classes":validation["classes"],**write(out,group,doc)})
    geo,coast=compile_coast()
    bounds=coast["bounds_map_km"]
    land=next(transform(to_map,shape(f["geometry"])) for f in geo["features"] if f["properties"]["kind"]=="coastal-land")
    sea=next(transform(to_map,shape(f["geometry"])) for f in geo["features"] if f["properties"]["kind"]=="sea")
    inland=next(transform(to_map,shape(f["geometry"])) for f in geo["features"] if f["properties"]["kind"]=="mapped-inland-water")
    if any(g.is_empty or not g.is_valid for g in (land,sea,inland)) or land.intersection(sea).area>1e-8:
        raise ValueError("Invalid corrected masks")
    mask_doc={"version":1,"entity_id":"territory:GL","pilot":"greenland-nuuk","projection":p,"bounds_map_km":bounds,
      "source":coast["source"],"source_feature_ids":coast["source_feature_ids"],"source_sha256":coast["source_sha256"],
      "validation":coast["validation"],"features":[{"type":"Feature","properties":{"kind":k},"geometry":mapping(g)}
      for k,g in (("coastal-land",land),("sea",sea),("mapped-inland-water",inland))]}
    mask_packet=write(out,"greenland-nuuk-coast-mask",mask_doc)
    # Sample corrected source mask on the unchanged, retained Nuuk 120 m raster grid.
    r=next(r for r in json.loads((RASTERS/"manifest.json").read_text())["regions"] if r["id"]=="greenland-nuuk")
    if not np.allclose(bounds,r["bounds_map_km"],rtol=0,atol=1e-6):
        raise ValueError("Nuuk mask and raster extents differ")
    folder=RASTERS/r["id"]
    arrays=[];frames=[];nodata=[]
    recs=[r["mask"],r["sources"]["elevation"],r["sources"]["land_cover"]]
    for rec in recs:
        checked(folder/rec["file"],rec)
        with rasterio.open(folder/rec["file"]) as src:
            arrays.append(src.read(1));frames.append((src.crs,src.transform,src.shape));nodata.append(src.nodata)
    if not frames[0]==frames[1]==frames[2] or list(frames[0][2])!=r["shape"]:
        raise ValueError("Nuuk raster alignment differs")
    original,elevation,cover=arrays
    rows,cols=np.indices(original.shape)
    tr=frames[0][1]
    east,north=tr*(cols+.5,rows+.5)
    x,y=east/1000-p["x0_km"],p["y1_km"]-north/1000
    corrected_land=contains_xy(land,x,y)
    corrected_sea=contains_xy(sea,x,y)
    corrected_water=contains_xy(inland,x,y)
    if (corrected_land & corrected_sea).any() or (corrected_water & ~corrected_land).any():
        raise ValueError("Mask samples overlap")
    dry=corrected_land & ~corrected_water
    # Do not promote absent observations or overwrite either original raster.
    valid_e=dry & np.isfinite(elevation) & (elevation!=nodata[1]) & (elevation>=0)
    valid_c=dry & (cover!=nodata[2]) & (cover!=80)
    def enc(a): return base64.b64encode(np.asarray(a,dtype="uint8").tobytes()).decode("ascii")
    codes=np.zeros(original.shape,np.uint8)
    codes[corrected_land]=1;codes[corrected_sea]=2;codes[corrected_water]=3
    counts={str(int(k)):int(n) for k,n in zip(*np.unique(codes,return_counts=True))}
    raster_doc={"version":1,"pilot":"greenland-nuuk","projection":p,"bounds_map_km":bounds,"shape":r["shape"],
      "spacing_m":120,"mask_codes":{"0":"unassigned","1":"coastal land excluding mapped inland water","2":"sea","3":"mapped inland water"},
      "corrected_mask":enc(codes),"elevation_render_eligible":enc(valid_e),"land_cover_render_eligible":enc(valid_c),
      "original_mask_sha256":recs[0]["sha256"],"elevation_sha256":recs[1]["sha256"],"cover_sha256":recs[2]["sha256"],
      "coast_mask_sha256":mask_packet["sha256"],"counts":counts,"eligible_elevation":int(valid_e.sum()),"eligible_cover":int(valid_c.sum()),
      "new_land_cells":int((dry & (original!=1)).sum()),"excluded_prior_land_cells":int(((original==1)&~dry).sum()),
      "limitations":"Raster mask eligibility only; no imputation. Infrastructure must use the vector mask for land-only rendering; bridges, piers and ferry traces must not be treated as ordinary dry-land features."}
    raster_packet=write(out,"greenland-nuuk-raster-mask",raster_doc)
    index={"version":1,"status":"offline-runtime-candidate","packets":packets,"nuuk_coast":mask_packet,
      "nuuk_raster_mask":{**raster_packet,**{k:raster_doc[k] for k in ("counts","eligible_elevation","eligible_cover","new_land_cells","excluded_prior_land_cells")}},
      "unavailable":[r for r in manifest["pilots"] if r["status"]!="prepared"]}
    (out/"index.json").write_bytes(canonical(index)+b"\n")
    print(json.dumps(index,ensure_ascii=False,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    build(p.parse_args().out)
