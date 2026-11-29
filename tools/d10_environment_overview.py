"""D10 generalized environmental acquisition; no runtime outputs."""
import argparse, hashlib, json, math, time
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import quote
import numpy as np
import rasterio
from rasterio.transform import from_origin
from rasterio.warp import reproject, Resampling
from rasterio.windows import from_bounds, Window
from scipy.io import netcdf_file
from shapely import make_valid, contains_xy
from shapely.geometry import shape
from tools.d10_north_atlantic import compile_staging
from pipeline.core.geo import NORDIC_LAEA

ROOT = Path(__file__).resolve().parents[1]
CRS = NORDIC_LAEA.replace("+units=km", "+units=m")
DEM = "https://oceanwatch.pifsc.noaa.gov/erddap/griddap/ETOPO_2022_v1_60s"
LC = "https://data.naturalcapitalalliance.stanford.edu/download/global/esa_CCI/ESA-CCI-LULC-300m-P1Y-2020-v2.1.1.tif"
CODES = {10:"Rainfed cropland",11:"Herbaceous cover",12:"Tree or shrub cover",20:"Irrigated or post-flooding cropland",30:"Mosaic cropland / natural vegetation",40:"Mosaic natural vegetation / cropland",50:"Broadleaved evergreen tree cover",60:"Broadleaved deciduous tree cover",61:"Closed broadleaved deciduous tree cover",62:"Open broadleaved deciduous tree cover",70:"Needleleaved evergreen tree cover",71:"Closed needleleaved evergreen tree cover",72:"Open needleleaved evergreen tree cover",80:"Needleleaved deciduous tree cover",81:"Closed needleleaved deciduous tree cover",82:"Open needleleaved deciduous tree cover",90:"Mixed leaf tree cover",100:"Mosaic tree and shrub / herbaceous",110:"Mosaic herbaceous / tree and shrub",120:"Shrubland",121:"Evergreen shrubland",122:"Deciduous shrubland",130:"Grassland",140:"Lichens and mosses",150:"Sparse vegetation",151:"Sparse tree",152:"Sparse shrub",153:"Sparse herbaceous",160:"Flooded tree cover fresh or brackish",170:"Flooded tree cover saline",180:"Flooded shrub or herbaceous cover",190:"Urban areas",200:"Bare areas",201:"Consolidated bare areas",202:"Unconsolidated bare areas",210:"Water bodies",220:"Permanent snow and ice"}
SPACING = {"territory:GL":4,"territory:NO-SV":2,"territory:NO-JM":1,"territory:FO":1}

def sha(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()

def save(path, doc):
    path.write_text(json.dumps(doc,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")

def bounded(url, path, maximum=32*1024*1024):
    meta=path.with_suffix(path.suffix+".json")
    if path.exists() or meta.exists():
        record=json.loads(meta.read_text())
        if record["url"]!=url or record["sha256"]!=sha(path): raise ValueError("Cache mismatch")
        return record
    with urlopen(Request(url,headers={"User-Agent":"NordicCiv-D10/1.0"}),timeout=75) as response:
        data=response.read(maximum+1)
        if len(data)>maximum: raise ValueError("Source exceeds byte budget")
        headers={k:response.headers.get(k) for k in ("ETag","Last-Modified","Content-Type")}
    path.write_bytes(data)
    record={"url":url,"sha256":sha(path),"bytes":path.stat().st_size,"headers":headers}
    save(meta,record)
    return record

def write(path, arr, transform, crs, nodata):
    with rasterio.open(path,"w",driver="GTiff",width=arr.shape[1],height=arr.shape[0],count=1,
                       dtype=arr.dtype,crs=crs,transform=transform,nodata=nodata,compress="deflate") as dst:
        dst.write(arr,1)
    with rasterio.open(path) as src:
        if src.transform!=transform or src.crs!=rasterio.crs.CRS.from_user_input(crs) or not np.array_equal(src.read(1),arr):
            raise ValueError("Raster roundtrip mismatch")
    return {"file":path.name,"bytes":path.stat().st_size,"sha256":sha(path)}

def source_elevation(folder, bb, stride):
    w,s,e,n=bb
    if w<0: w+=360; e+=360
    query=f"z[({s:.6f}):{stride}:({n:.6f})][({w:.6f}):{stride}:({e:.6f})]"
    url=DEM+".nc?"+quote(query,safe=":(),")
    path=folder/"etopo-window.nc"
    provenance=bounded(url,path)
    with netcdf_file(path,"r",mmap=False) as nc:
        lat=nc.variables["latitude"][:].copy(); lon=nc.variables["longitude"][:].copy()
        z=nc.variables["z"][:].astype("float32")
    lon=np.where(lon>180,lon-360,lon)
    if lat[0]<lat[-1]: lat=lat[::-1]; z=z[::-1,:]
    dx=float(np.diff(lon).mean()); dy=float(-np.diff(lat).mean())
    if z.shape!=(len(lat),len(lon)) or dx<=0 or dy<=0 or not np.allclose(np.diff(lon),dx) or not np.allclose(np.diff(lat),-dy):
        raise ValueError("Unexpected ETOPO grid")
    if not np.isclose(dx,stride/60) or not np.isclose(dy,stride/60): raise ValueError("Unexpected ETOPO spacing")
    z[~np.isfinite(z) | (z < -12000) | (z > 10000)]=-99999
    return z,from_origin(lon[0]-dx/2,lat[0]+dy/2,dx,dy),-99999,provenance

def source_cover(folder, bb, spacing):
    path=folder/"cci-window.tif"; meta=folder/"cci-window.json"
    if path.exists() or meta.exists():
        record=json.loads(meta.read_text())
        if record["sha256"]!=sha(path) or record["url"]!=LC or record["bbox"]!=bb or record["spacing_km"]!=spacing: raise ValueError("Cache mismatch")
    else:
        with urlopen(Request(LC,headers={"Range":"bytes=0-15"}),timeout=45) as response:
            if response.status!=206 or len(response.read(17))!=16: raise ValueError("Range access unavailable")
            headers={k:response.headers.get(k) for k in ("Content-Range","ETag","Last-Modified")}
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",GDAL_HTTP_TIMEOUT="45",GDAL_HTTP_MAX_RETRY="0",GDAL_CACHEMAX=32*1024*1024):
            with rasterio.open(LC) as src:
                if src.crs!=rasterio.crs.CRS.from_epsg(4326) or src.count!=1 or src.dtypes[0]!="uint8" or not (0.002<abs(src.res[0])<0.004):
                    raise ValueError("Unexpected ESA CCI format")
                win=from_bounds(*bb,transform=src.transform).round_offsets().round_lengths()
                win=Window(win.col_off-2,win.row_off-2,win.width+4,win.height+4).intersection(Window(0,0,src.width,src.height))
                # Use existing overviews for large windows; do not read unbounded native data.
                factor=1
                if win.width*win.height>12_000_000:
                    factors=[v for v in src.overviews(1) if win.width*win.height/v**2<=12_000_000]
                    if not factors: raise ValueError("No sufficiently bounded source overview")
                    factor=min(factors)
                h=math.ceil(win.height/factor); w=math.ceil(win.width/factor)
                if h*w>12_100_000: raise ValueError("Window exceeds sample budget")
                a=src.read(1,window=win,out_shape=(h,w),resampling=Resampling.nearest,masked=True).filled(0)
                if np.any(~np.isin(a,[0,*CODES])): raise ValueError("Unexpected CCI source class")
                tr=src.window_transform(win)*rasterio.Affine.scale(win.width/w,win.height/h)
                record=write(path,a,tr,src.crs,0)|{"url":LC,"bbox":bb,"spacing_km":spacing,"headers":headers,"overview_factor":factor,"native_resolution":list(src.res),"source_window":list(win.flatten())}
        save(meta,record)
    with rasterio.open(path) as src: return src.read(1),src.transform,0,record

def main(out):
    out.mkdir(parents=True,exist_ok=True)
    overview_path=ROOT/"data/prepared/d10/north-atlantic-overview.json"
    doc=json.loads(overview_path.read_text()); compiled=compile_staging()
    p=doc["projection"]
    save(out/"glaciated-area-and-inland-water.json",compiled)
    manifest={"schema_version":1,"status":"overview_staging_only","projection":p,"legacy_grid":doc["legacy_grid"],"territorial_source_sha256":sha(overview_path),
      "sources":{"elevation":{"product":"NOAA ETOPO 2022 v1 60 arc-second ice surface","url":DEM+".html","license":"Free use and redistribution; NOAA NCEI attribution","vertical_datum":"EGM2008","meaning":"Ice surface height, not ice thickness or bedrock; includes bathymetry outside land."},
      "land_cover":{"product":"ESA CCI/C3S 2020 v2.1.1, 300 m","url":LC,"license":"CC BY 4.0","license_url":"https://creativecommons.org/licenses/by/4.0/","attribution":"ESA Climate Change Initiative and Copernicus Climate Change Service land cover 2020 v2.1.1; subset and reprojected; distributed by Natural Capital Alliance","catalogue":"https://data.naturalcapitalalliance.stanford.edu/dataset/sts-1fbca90a60162980aa8b3c4fb9881f40ddf1277cc2293ae1e64d9068","codes":CODES},
      "geometry":{"file":"glaciated-area-and-inland-water.json","sha256":sha(out/"glaciated-area-and-inland-water.json"),"bytes":(out/"glaciated-area-and-inland-water.json").stat().st_size}},
      "semantics":{"permanent_land_ice":"Natural Earth mapped glaciated areas, independent of CCI class 220 permanent snow and ice","seasonal_snow":"Not acquired; requires date-specific snow product","sea_ice":"Not acquired; requires separate dated marine observation","tundra":"Not acquired as biome; CCI vegetation classes are not tundra labels","exposed_rock":"CCI consolidated bare areas, not proof of rock lithology","grassland":"CCI 130","inland_water":"Natural Earth mapped lakes; CCI 210 water bodies includes coastline disagreements"},"regions":[]}
    for item in sorted(doc["land"],key=lambda x:SPACING[x["entity_id"]]):
        eid=item["entity_id"]; step=SPACING[eid]; folder=out/eid.replace("territory:",""); folder.mkdir(exist_ok=True)
        l,t,r,b=item["bbox"]; l=math.floor(l/step)*step; t=math.floor(t/step)*step; r=math.ceil(r/step)*step; b=math.ceil(b/step)*step
        w,h=round((r-l)/step),round((b-t)/step)
        if not 0<w*h<500_000: raise ValueError("Overview exceeds pixel budget")
        tr=from_origin((l+p["x0_km"])*1000,(p["y1_km"]-t)*1000,step*1000,step*1000)
        x,y=np.meshgrid(l+(np.arange(w)+.5)*step,t+(np.arange(h)+.5)*step)
        mask=contains_xy(make_valid(shape(item["geometry"])),x,y)
        bb=[item["wgs84_bbox"][0]-.2,item["wgs84_bbox"][1]-.2,item["wgs84_bbox"][2]+.2,item["wgs84_bbox"][3]+.2]
        rec={"entity_id":eid,"bounds_map_km":[l,t,r,b],"spacing_km":step,"shape":[h,w],"land_cells":int(mask.sum()),"layers":{}}
        manifest["regions"].append(rec)
        rec["mask"]=write(folder/"land-mask.tif",mask.astype("uint8"),tr,CRS,255)
        for name,fetch,method,nd,dtype in [("elevation",lambda:source_elevation(folder,bb,2 if step==4 else 1),Resampling.bilinear,-99999,"float32"),("land_cover",lambda:source_cover(folder,bb,step),Resampling.nearest,0,"uint8")]:
            started=time.monotonic()
            try:
                a,src_tr,src_nd,source=fetch()
                dest=np.full((h,w),nd,dtype=dtype)
                reproject(a,dest,src_transform=src_tr,src_crs="EPSG:4326",src_nodata=src_nd,dst_transform=tr,dst_crs=CRS,dst_nodata=nd,resampling=method)
                dest[~mask]=nd
                valid=mask & (dest!=nd)
                if not valid.any(): raise ValueError("No valid source cells")
                if name=="land_cover" and np.any(~np.isin(dest[valid],list(CODES))): raise ValueError("Unexpected output codes")
                entry=write(folder/(name+".tif"),dest,tr,CRS,nd)|{"source_window":source,"status":"prepared" if valid.sum()==mask.sum() else "partial","valid_land_cells":int(valid.sum()),"missing_land_cells":int(mask.sum()-valid.sum()),"nodata":nd,"resampling":method.name}
                if name=="elevation": entry["range_m"]=[float(dest[valid].min()),float(dest[valid].max())]
                else: entry["class_counts"]={str(int(k)):int(v) for k,v in zip(*np.unique(dest[valid],return_counts=True))}
            except Exception as exc: entry={"status":"blocked","error":str(exc)[:500]}
            entry["elapsed_seconds"]=round(time.monotonic()-started,2)
            rec["layers"][name]=entry
            save(out/"manifest.json",manifest)
            print(eid,name,json.dumps(entry,ensure_ascii=False),flush=True)
    if not any(v["status"] in ("prepared","partial") for r in manifest["regions"] for v in r["layers"].values()):
        raise RuntimeError("No raster source acquired")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--out",required=True,type=Path); main(p.parse_args().out)
