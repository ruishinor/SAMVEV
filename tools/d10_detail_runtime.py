"""Compile source-backed territorial overview relief and bounded detail for the existing map.

No source downloads. Retained OSM records are separately attributed; the Nuuk
coastal land mask supersedes generalized land only within the validated pilot.
Elevation is 2D shaded relief, not a pitched mesh. Missing samples remain missing.
"""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from shapely import contains_xy, make_valid
from shapely.geometry import Point, box, mapping, shape
from shapely.ops import transform, unary_union

from pipeline.core.geo import Frame
from tools.d10_coast_mask import compile_coast
from tools.d10_preserve_artifacts import check as check_acquired
from tools.d10_preserve_detail import check as check_detail
from tools.d10_preserve_remaining_water import check as check_water
from tools.d10_north_atlantic import ROOT, STAGING

OUT=ROOT/"web/data/territory-detail"
ACQUIRED=STAGING/"acquired"
OVERVIEW=STAGING/"environment-overview"
CCI={10:(166,170,105),20:(166,170,105),30:(159,165,107),40:(159,165,107),
     50:(75,112,74),60:(85,119,76),70:(76,104,71),80:(78,110,75),90:(78,110,75),
     100:(118,141,95),110:(135,152,102),120:(137,151,103),130:(153,165,111),
     140:(145,152,115),150:(150,150,125),160:(112,148,117),170:(112,148,117),
     180:(112,148,117),190:(166,155,143),200:(168,162,147),220:(221,232,235)}
WC={10:(76,115,73),20:(137,151,103),30:(153,165,111),40:(166,170,105),
    50:(166,155,143),60:(168,162,147),70:(221,232,235),90:(112,148,117),
    95:(95,132,95),100:(145,152,115)}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(",",":"),sort_keys=True)+"\n",encoding="utf-8",newline="\n")
    return {"file":path.name,"bytes":path.stat().st_size,"sha256":sha(path)}


def raster(path,expected=None):
    if expected and sha(path)!=expected:
        raise ValueError(f"Raster hash differs: {path}")
    with rasterio.open(path) as src:
        a=src.read(1,masked=True)
        return np.asarray(a.data),~np.ma.getmaskarray(a),src.transform,src.crs


def aligned(arrays):
    if any(a[0].shape!=arrays[0][0].shape or a[2]!=arrays[0][2] or a[3]!=arrays[0][3] for a in arrays):
        raise ValueError("Raster alignment differs")


def paint(path,heights,hvalid,classes,cvalid,dry,palette,water_code,step,*,relief_color=None):
    # Never paint water, unknown classes, negative/missing elevations as dry relief.
    known=np.isin(classes,list(palette))
    valid=dry & cvalid & known & (classes!=water_code) & hvalid & np.isfinite(heights) & (heights>=0)
    rgba=np.zeros((*classes.shape,4),np.uint8)
    if relief_color is None:
        for code,color in palette.items():
            rgba[valid & (classes==code),:3]=color
    else:
        rgba[valid,:3]=relief_color
    z=np.where(valid,heights,0).astype(float)
    gy,gx=np.gradient(z,step,step)
    neighbors=valid.copy()
    neighbors[1:,:]&=valid[:-1,:]
    neighbors[:-1,:]&=valid[1:,:]
    neighbors[:,1:]&=valid[:,:-1]
    neighbors[:,:-1]&=valid[:,1:]
    shade=np.where(neighbors,np.clip(1+(.45*gx-.6*gy),.78,1.22),1)
    rgba[:,:,:3]=np.clip(rgba[:,:,:3]*shade[:,:,None],0,255).astype(np.uint8)
    rgba[valid,3]=255
    Image.fromarray(rgba,"RGBA").save(path,optimize=False)
    return {"file":path.name,"bytes":path.stat().st_size,"sha256":sha(path),
            "valid_painted_cells":int(valid.sum()),"dry_mask_cells":int(dry.sum()),
            "missing_or_disputed_cells":int((dry & ~valid).sum())}


def parts(g,kinds):
    if g.is_empty: return
    if g.geom_type in kinds:
        yield g
    elif hasattr(g,"geoms"):
        for p in g.geoms: yield from parts(p,kinds)


def source_features(folder,frame,dry=None,*,focus_name=None):
    source=read(folder/"source.json")
    validation=read(folder/"validation.json")
    path=folder/"features.geojson.gz"
    if sha(path)!=validation["output"]["sha256"]:
        raise ValueError("Retained vector hash differs")
    rows=json.loads(gzip.decompress(path.read_bytes()))["features"]
    if len(rows)!=validation["features"]: raise ValueError("Vector count differs")
    focus=None
    if focus_name:
        points=[r for r in rows if r["properties"].get("name")==focus_name and
                r["properties"]["kind"]=="named-place" and r["geometry"]["type"]=="Point"]
        if len(points)!=1:
            raise ValueError(f"Expected one place point for {focus_name}")
        row=points[0]
        xy=frame.from_ll(*row["geometry"]["coordinates"])
        if not box(*source["boundsMapKm"]).covers(Point(xy)) or not dry.covers(Point(xy)):
            raise ValueError(f"{focus_name} is outside mapped pilot land")
        focus={"name":focus_name,"source_id":row["properties"]["sourceId"],"xy":list(xy)}
    result=[]
    for row in rows:
        k=row["properties"]["kind"]
        if k not in {"building-area","road-or-path","rail","water-area","waterway-line","coastline-line","pier","pier-area","quay","quay-area","bridge","bridge-area","ferry-way","aeroway-line","aeroway-area"}:
            continue
        g=make_valid(transform(lambda x,y,z=None:frame.from_ll(x,y),shape(row["geometry"])))
        # Land-only objects must not be drawn on the corrected sea or inland water.
        # Explicit bridges, tunnels, ferries and piers retain their mapped geometry.
        tags=row["properties"]
        crossing=tags.get("bridge") not in (None,"no") or tags.get("tunnel") not in (None,"no")
        if dry is not None and k in {"building-area","road-or-path","rail","aeroway-area","aeroway-line"} and not crossing:
            g=g.intersection(dry)
        allowed={"Polygon"} if k.endswith("-area") else {"LineString"}
        for i,p in enumerate(parts(g,allowed)):
            if not p.is_valid: raise ValueError("Invalid projected detail geometry")
            result.append({"id":row["id"]+":"+str(i),"kind":k,"geometry":mapping(p)})
    return result,source,focus


def extend_longyearbyen(base,frame,folder):
    """Recompile the retained settlement against this packet's existing dry-land mask."""
    from collections import Counter
    source=read(folder/"source.json");v=read(folder/"validation.json")
    for name,d in [("source.osm.gz",source["retainedSource"]),("features.geojson.gz",v["output"]),("source.json",v["source"])]:
        p=folder/name
        if p.stat().st_size!=d["bytes"] or sha(p)!=d["sha256"]: raise ValueError("Settlement source hash differs")
    if source["source"]!="OpenStreetMap contributors" or source["licence"]!="ODbL 1.0":
        raise ValueError("Settlement source contract differs")
    if base["bounds"]!=source["boundsMapKm"] or len(base["features"])!=32: raise ValueError("Pilot extent or water inventory differs")
    dry=shape(base["masks"]["coastal-land"]).difference(shape(base["masks"]["mapped-inland-water"]))
    features,_,_=source_features(folder,frame,dry)
    if not features or {f["kind"] for f in features}!={"building-area","road-or-path"}: raise ValueError("Settlement classes missing")
    extent=box(*base["bounds"])
    for f in features:
        g=shape(f["geometry"])
        if not g.is_valid or not extent.buffer(1e-8).covers(g) or not dry.buffer(1e-8).covers(g): raise ValueError("Settlement escapes retained dry-land mask")
    all_features=base["features"]+features
    if len({f["id"] for f in all_features})!=len(all_features): raise ValueError("Duplicate runtime ID")
    data={**base,"features":all_features,"snapshots":base["snapshots"]+[source["snapshot"]],
          "settlement_source":{"retrieved_utc":source["snapshot"],"time_basis":source["snapshotBasis"],"source_sha256":v["output"]["sha256"],"source_counts":v["classes"],"runtime_counts":dict(Counter(f["kind"] for f in features)),"limitations":"Selected mapped buildings and ordinary surface roads/paths; clipped to retained dry land; not a complete inventory, routing or operational status."}}
    return data


def build(out=OUT):
    check_water()
    check_acquired();check_detail()
    out.mkdir(parents=True,exist_ok=True)
    territorial_overview=read(STAGING/"north-atlantic-overview.json")
    projection=territorial_overview["projection"]
    jm=next(r for r in territorial_overview["land"] if r["entity_id"]=="territory:NO-JM")
    assert jm["source_publisher"]=="Norsk Polarinstitutt"
    jm_land=shape(jm["geometry"])
    frame=Frame(projection["x0_km"],projection["y1_km"])
    idx={"schema_version":1,"projection":projection,"overview":[],"details":[]}
    overview=read(OVERVIEW/"manifest.json")
    for region in overview["regions"]:
        eid=region["entity_id"];key=eid.split(":")[1];folder=OVERVIEW/key
        h=raster(folder/"elevation.tif",region["layers"]["elevation"]["sha256"])
        c=raster(folder/"land_cover.tif",region["layers"]["land_cover"]["sha256"])
        m=raster(folder/"land-mask.tif")
        aligned([h,c,m])
        # CCI subclass codes preserve parent color only for presentation.
        classes=c[0].copy()
        for child in (11,12,61,62,71,72,81,82,121,122,151,152,153,201,202):
            classes[c[0]==child]=child//10*10
        dry_mask=m[1]&(m[0]==1)
        if key=="NO-JM":
            # Restrict retained samples to corrected land without extrapolation.
            l,t,r,b=region["bounds_map_km"]
            x,y=np.meshgrid(l+(np.arange(h[0].shape[1])+.5)*(r-l)/h[0].shape[1],
                            t+(np.arange(h[0].shape[0])+.5)*(b-t)/h[0].shape[0])
            dry_mask &= contains_xy(jm_land,x,y)
        img=paint(out/f"overview-{key}.png",h[0],h[1],classes,c[1],dry_mask,CCI,210,region["spacing_km"]*1000)
        if key=="NO-JM":
            img["land_mask_source"]=jm["source_id"]
            img["land_mask_method"]="intersection of retained sample coverage and J50 land at raster cell centres"
        idx["overview"].append({"entity_id":eid,"bounds":region["bounds_map_km"],"image":img})
    detail_root=ACQUIRED/"detail-recovery/osm"
    water_root=ACQUIRED/"remaining-water/osm"
    groups=[("nuuk","territory:GL",["greenland-nuuk-settlement","greenland-nuuk-water"]),
            ("klaksvik","territory:FO",["faroe-klaksvik-settlement"]),
            ("torshavn","territory:FO",[]),
            ("longyearbyen","territory:NO-SV",["svalbard-longyearbyen-water"]),
            ("jan-mayen","territory:NO-JM",[])]
    for key,eid,names in groups:
        folders=[detail_root/n for n in names]
        if key in {"klaksvik","torshavn"}:
            folders.append(water_root/f"{key}-water")
        if key=="jan-mayen":
            folders.append(ACQUIRED/"infrastructure/osm/jan-mayen")
        masks=None
        if key in {"nuuk","longyearbyen"}:
            geo,coast=compile_coast(folders[-1],entity_id=eid,pilot=names[-1].removesuffix("-water"))
            masks={f["properties"]["kind"]:make_valid(transform(lambda x,y,z=None:frame.from_ll(x,y),shape(f["geometry"]))) for f in geo["features"]}
            dry=masks["coastal-land"].difference(masks["mapped-inland-water"])
        else:
            dry=jm_land if key=="jan-mayen" else None
        features=[];sources=[];focus=None
        for folder in folders:
            rows,source,focus=source_features(folder,frame,dry,focus_name="Olonkinbyen" if key=="jan-mayen" else None)
            if key=="jan-mayen":
                rows=[r for r in rows if r["kind"]!="coastline-line"]
            features.extend(rows);sources.append(source)
        bounds=sources[0]["boundsMapKm"]
        if key=="klaksvik":
            if not box(*bounds).buffer(1e-9).covers(box(*sources[1]["boundsMapKm"])):
                raise ValueError("Klaksvík water window exceeds the settlement window")
        elif any(not np.allclose(s["boundsMapKm"],bounds,atol=1e-9,rtol=0) for s in sources):
            raise ValueError("Detail extents differ")
        data={"schema_version":1,"id":key,"entity_id":eid,"bounds":bounds,"features":features,
              "attribution":"© OpenStreetMap contributors","license":"https://opendatacommons.org/licenses/odbl/1-0/",
              "snapshots":[s["snapshot"] for s in sources]}
        if masks:
            data["masks"]={k:mapping(g) for k,g in masks.items()}
            data["coast_validation"]=coast["validation"]
        if key=="nuuk":
            region=next(r for r in read(ACQUIRED/"rasters/manifest.json")["regions"] if r["id"]=="greenland-nuuk")
            if not np.allclose(region["bounds_map_km"],bounds,atol=1e-9,rtol=0):raise ValueError("Nuuk raster and coast extent differ")
            folder=ACQUIRED/"rasters/greenland-nuuk"
            h=raster(folder/"elevation-120m.tif",region["sources"]["elevation"]["sha256"])
            c=raster(folder/"worldcover-120m.tif",region["sources"]["land_cover"]["sha256"])
            aligned([h,c])
            l,t,r,b=bounds
            x,y=np.meshgrid(l+(np.arange(h[0].shape[1])+.5)*(r-l)/h[0].shape[1],t+(np.arange(h[0].shape[0])+.5)*(b-t)/h[0].shape[0])
            dry_cells=contains_xy(dry,x,y)
            data["image"]=paint(out/"nuuk-relief.png",h[0].astype(float)*.25,h[1],c[0],c[1],dry_cells,WC,80,120,
                                relief_color=(120,144,120))
            data["image"]["style"]="shaded-relief"
        if key=="longyearbyen":
            data=extend_longyearbyen(data,frame,ACQUIRED/"longyearbyen-settlement")
            features=data["features"]
        desc=write(out/f"{key}.json",data)
        entry={"id":key,"entity_id":eid,"bounds":bounds,"packet":desc,"features":len(features)}
        if key=="torshavn":
            entry["place_id"]="ne-place:1159146943"
        if focus:
            entry["focus"]=focus
        idx["details"].append(entry)
    idx["limitations"]=["The overview uses ESA CCI land cover and NOAA ETOPO. Cells with conflicting data are left unshaded.",
                         "Nuuk's pilot uses 120 m elevation samples for shading. WorldCover helps screen the samples for water.",
                         "Roads, buildings and water are mapped only where the selected OpenStreetMap extracts include them."]
    write(out/"index.json",idx)
    print(json.dumps(idx,ensure_ascii=False,indent=2))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out",type=Path,default=OUT)
    build(parser.parse_args().out)
