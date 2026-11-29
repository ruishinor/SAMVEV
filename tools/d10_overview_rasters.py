"""Generalized territorial raster acquisition in the existing Nordic LAEA frame.

Acquire only the source windows needed by the territory's overview grid.
ETOPO is ice-surface elevation; WorldCover remains native categorical codes.
No runtime, grid ID or statistical changes.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.transform import from_origin
from rasterio.windows import Window, from_bounds
from scipy.ndimage import map_coordinates
from pyproj import CRS
from shapely import contains_xy, make_valid
from shapely.geometry import shape

from pipeline.core.geo import Frame
from tools import d05_landcover as cover
from pipeline.terrain_pilot import ROOT

ETOPO_URL = ("https://www.ngdc.noaa.gov/mgg/global/relief/ETOPO2022/data/60s/"
             "60s_surface_elev_gtif/ETOPO_2022_v1_60s_N90W180_surface.tif")
SPACING = {"territory:GL": 5000, "territory:NO-SV": 2000,
           "territory:NO-JM": 1000, "territory:FO": 1000}
MAX_GRID_CELLS = 300_000
MAX_TILES = 240
MAX_DEM_WINDOW = 12_000_000
WC_NODATA = 255
DEM_NODATA = -9999.0


def probe(url):
    with urlopen(Request(url, headers={"Range": "bytes=0-15"}), timeout=30) as response:
        data = response.read(17)
        if response.status != 206 or len(data) != 16 or not response.headers.get("Content-Range", "").startswith("bytes 0-15/"):
            raise ValueError("Source does not support bounded HTTP range reads")
        return {key: response.headers.get(key) for key in ("ETag", "Last-Modified", "Content-Range")}


def window_for(src, lon, lat, padding=2):
    w = from_bounds(float(lon.min()), float(lat.min()), float(lon.max()), float(lat.max()), src.transform)
    x0 = max(0, math.floor(w.col_off) - padding)
    y0 = max(0, math.floor(w.row_off) - padding)
    x1 = min(src.width, math.ceil(w.col_off + w.width) + padding)
    y1 = min(src.height, math.ceil(w.row_off + w.height) + padding)
    if x0 >= x1 or y0 >= y1:
        raise ValueError("Source window outside raster")
    return Window(x0, y0, x1-x0, y1-y0)


def verify_source(src, allow_vertical=False):
    if src.count != 1 or not src.crs:
        raise ValueError(f"Unexpected source band count or CRS: {src.count}, {src.crs}")
    crs = CRS.from_wkt(src.crs.to_wkt())
    horizontal = crs
    if crs.is_compound and allow_vertical:
        components = crs.sub_crs_list
        if len(components) != 2 or not components[1].is_vertical:
            raise ValueError(f"Unexpected compound CRS: {crs.name}")
        vertical = components[1]
        if vertical.to_epsg() != 3855 and "EGM2008" not in vertical.name.upper():
            raise ValueError(f"Unexpected vertical datum: {vertical.name}")
        horizontal = components[0]
    if not horizontal.equals(CRS.from_epsg(4326), ignore_axis_order=True):
        raise ValueError(f"Unexpected horizontal CRS: {crs.name}, {crs.to_authority()}")
    if src.transform.b != 0 or src.transform.d != 0 or src.transform.a <= 0 or src.transform.e >= 0:
        raise ValueError("Unexpected source transform")
    return crs.to_wkt()


def elevation(lon, lat):
    meta = probe(ETOPO_URL)
    with rasterio.open(ETOPO_URL) as src:
        source_crs = verify_source(src, allow_vertical=True)
        window = window_for(src, lon, lat)
        if window.width*window.height > MAX_DEM_WINDOW:
            raise ValueError("ETOPO window exceeds pixel cap")
        a = src.read(1, window=window, masked=True).astype("float32").filled(np.nan)
        t = src.window_transform(window)
        col = (lon-t.c)/t.a - .5
        row = (lat-t.f)/t.e - .5
        result = map_coordinates(a, [row, col], order=1, mode="nearest", prefilter=False)
        result[~np.isfinite(result)] = DEM_NODATA
        meta.update(window=list(window.flatten()), native_spacing_degrees=list(src.res),
                    native_shape=[src.height, src.width], source_nodata=src.nodata, source_crs_wkt=source_crs)
    return result, meta


def land_cover(lon, lat, spacing):
    out = np.full(lon.shape, WC_NODATA, dtype=np.uint8)
    south = (np.floor(lat/3)*3).astype(int)
    west = (np.floor(lon/3)*3).astype(int)
    tiles = sorted(set(zip(south.tolist(), west.tolist())))
    if len(tiles) > MAX_TILES:
        raise ValueError("WorldCover tile count exceeds cap")
    sources, failures = [], []
    template = cover.SOURCES["worldcover"]["urlTemplate"]
    for s, w in tiles:
        mask = (south == s) & (west == w)
        key = cover.worldcover_tile_name(s,w)
        url = template.format(tile=key)
        try:
            meta = probe(url)
            with rasterio.open(url) as src:
                verify_source(src)
                if src.dtypes[0] != "uint8":
                    raise ValueError("Unexpected WorldCover class storage")
                win = window_for(src, lon[mask], lat[mask], padding=2)
                # Coarse overview reads avoid downloading full 10 m windows. The
                # resulting classes are representative nearest samples, not area shares.
                factor = max(1, int(spacing/80))
                h = max(1, math.ceil(win.height/factor))
                wid = max(1, math.ceil(win.width/factor))
                if h*wid > 5_000_000:
                    raise ValueError("WorldCover read exceeds pixel cap")
                a = src.read(1, window=win, out_shape=(h,wid), resampling=Resampling.nearest,
                             masked=True).filled(WC_NODATA)
                t = src.window_transform(win) * rasterio.Affine.scale(win.width/wid,win.height/h)
                rr = np.floor((lat[mask]-t.f)/t.e).astype(int)
                cc = np.floor((lon[mask]-t.c)/t.a).astype(int)
                inside = (rr>=0)&(rr<h)&(cc>=0)&(cc<wid)
                v = np.full(rr.shape, WC_NODATA, dtype=np.uint8)
                v[inside] = a[rr[inside],cc[inside]]
                v[~np.isin(v, cover.SOURCES["worldcover"]["validCodes"])] = WC_NODATA
                out[mask] = v
                meta.update(tile=key, url=url, requested_cells=int(mask.sum()),
                            valid_cells=int((v!=WC_NODATA).sum()), window=list(win.flatten()),
                            read_shape=[h,wid], source_overviews=src.overviews(1))
                sources.append(meta)
        except Exception as exc:
            failures.append({"tile":key,"url":url,"error":str(exc)[:500],"requested_cells":int(mask.sum())})
    return out, sources, failures


def write_raster(path, data, transform, nodata):
    with rasterio.open(path,"w",driver="GTiff",width=data.shape[1],height=data.shape[0],
                       count=1,dtype=data.dtype,crs=cover.CRS,transform=transform,
                       nodata=nodata,compress="deflate") as dst:
        dst.write(data,1)
    with rasterio.open(path) as src:
        if src.transform != transform or not np.array_equal(src.read(1),data):
            raise ValueError("Raster readback differs")
    return {"file":path.name,"sha256":cover.digest(path),"bytes":path.stat().st_size}


def prepare(entity_id, out):
    doc=json.loads((ROOT/"data/prepared/d10/north-atlantic-overview.json").read_text(encoding="utf-8"))
    p=doc["projection"]
    if any(p[k]!=cover.PROJ[k] for k in ("proj4","x0_km","y1_km")):
        raise ValueError("Territory frame differs from existing raster frame")
    geom=make_valid(shape(next(r for r in doc["land"] if r["entity_id"]==entity_id)["geometry"]))
    spacing=SPACING[entity_id]
    step=spacing/1000
    xmin,ymin,xmax,ymax=geom.bounds
    l,t=math.floor(xmin/step)*step,math.floor(ymin/step)*step
    r,b=math.ceil(xmax/step)*step,math.ceil(ymax/step)*step
    w,h=round((r-l)/step),round((b-t)/step)
    if not 0<w*h<=MAX_GRID_CELLS:
        raise ValueError("Territory grid exceeds configured cap")
    x,y=np.meshgrid(l+(np.arange(w)+.5)*step,t+(np.arange(h)+.5)*step)
    land=contains_xy(geom,x,y)
    if not land.any():
        raise ValueError("No land centres at overview spacing")
    frame=Frame(p["x0_km"],p["y1_km"])
    lon,lat=frame.to_ll(x[land],y[land])
    transform=from_origin((l+p["x0_km"])*1000,(p["y1_km"]-t)*1000,spacing,spacing)
    out.mkdir(parents=True,exist_ok=True)
    report={"schema_version":1,"entity_id":entity_id,"projection":p,"spacing_m":spacing,
            "shape":[h,w],"bounds_map_km":[l,t,r,b],"land_cells":int(land.sum()),
            "coverage":"Cell centres inside generalized territorial land geometry. Small islets may be missed; no new hex IDs.",
            "mask":write_raster(out/"land-mask.tif",land.astype("uint8"),transform,255),"sources":{}}
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR",CPL_VSIL_CURL_ALLOWED_EXTENSIONS=".tif",
                      GDAL_HTTP_TIMEOUT="30",GDAL_HTTP_MAX_RETRY="0",GDAL_CACHEMAX=64*1024*1024):
        try:
            values, meta=elevation(lon,lat)
            a=np.full(land.shape,DEM_NODATA,dtype="float32")
            a[land]=values
            valid=values!=DEM_NODATA
            if not valid.any():
                raise ValueError("No elevation samples")
            report["sources"]["elevation"]={"status":"complete" if valid.all() else "partial",
                "source":"NOAA NCEI ETOPO 2022 v1 60 arc-second ice surface",
                "url":ETOPO_URL,"doi":"10.25921/fd45-gt74","license":"NOAA public data; cite NCEI",
                "vertical_datum":"EGM2008","units":"metres","resampling":"bilinear centre samples",
                "nodata":DEM_NODATA,"missing_land_cells":int((~valid).sum()),
                "range_m":[float(values[valid].min()),float(values[valid].max())],
                "negative_land_samples":int((values[valid]<0).sum()),"input":meta,
                **write_raster(out/"elevation.tif",a,transform,DEM_NODATA)}
        except Exception as exc:
            report["sources"]["elevation"]={"status":"unavailable","error":str(exc)[:500]}
        cover.save_json(out/"manifest.json",report)
        try:
            values,inputs,failures=land_cover(lon,lat,spacing)
            a=np.full(land.shape,WC_NODATA,dtype="uint8")
            a[land]=values
            valid=values!=WC_NODATA
            report["sources"]["land_cover"]={"status":"complete" if valid.all() else ("partial" if valid.any() else "unavailable"),
                "source":cover.SOURCES["worldcover"],"nodata":WC_NODATA,
                "resampling":"nearest representative samples from decimated source windows; not majority class",
                "missing_land_cells":int((~valid).sum()),"class_counts":{str(int(k)):int(v) for k,v in zip(*np.unique(values[valid],return_counts=True))},
                "inputs":inputs,"unavailable_tiles":failures,
                **write_raster(out/"land-cover.tif",a,transform,WC_NODATA)}
        except Exception as exc:
            report["sources"]["land_cover"]={"status":"unavailable","error":str(exc)[:500]}
    cover.save_json(out/"manifest.json",report)
    print(json.dumps({**report,"sources":{k:{a:b for a,b in v.items() if a not in ("inputs","unavailable_tiles")} for k,v in report["sources"].items()}},ensure_ascii=False))
    if not any(s["status"] in ("complete","partial") for s in report["sources"].values()):
        raise RuntimeError("Neither overview source supplied valid observations")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--entity",required=True,choices=SPACING)
    parser.add_argument("--out",required=True,type=Path)
    args=parser.parse_args()
    prepare(args.entity,args.out)
