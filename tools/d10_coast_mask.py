"""Compile a bounded land/sea mask from directed OSM coastline geometry.

OSM coastline direction places land on the left, sea on the right. The source
lines are clipped by R02 to the exact pilot extent. Polygonize with that extent
and require every face to have consistent directed-coast votes. No inference
from WorldCover or the generalized Natural Earth land mask. Inland water is a
separate intersection with the coastal land mask.
"""
from __future__ import annotations

import argparse
import collections
import gzip
import hashlib
import json
import math
from pathlib import Path

from pyproj import CRS, Transformer
from shapely import contains_xy, set_precision, snap
from shapely.geometry import box, mapping, MultiPoint, Point, shape
from shapely.ops import polygonize, transform, unary_union

from tools.d10_preserve_detail import OUT, check
from tools.d10_north_atlantic import ROOT

PRECISION_M=.001
BOUNDARY_TOLERANCE_M=.01
SOURCE=OUT/"osm/greenland-nuuk-water"


def compile_coast(source_dir=SOURCE, *, entity_id="territory:GL", pilot="greenland-nuuk"):
    check()
    source=json.loads((source_dir/"source.json").read_text(encoding="utf-8"))
    validation=json.loads((source_dir/"validation.json").read_text(encoding="utf-8"))
    raw=(source_dir/"features.geojson.gz").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=validation["output"]["sha256"]:
        raise ValueError("Source feature digest mismatch")
    features=json.loads(gzip.decompress(raw))["features"]
    if len(features)!=validation["features"] or len({f["id"] for f in features})!=len(features):
        raise ValueError("Source feature inventory differs")
    p=json.loads((ROOT/"data/prepared/d10/north-atlantic-overview.json").read_text())["projection"]
    crs=CRS.from_user_input(p["proj4"].replace("+units=km","+units=m"))
    if not crs.equals(CRS.from_user_input(source["projection"]),ignore_axis_order=True):
        raise ValueError("Source and established map frame differ")
    forward=Transformer.from_crs("EPSG:4326",crs,always_xy=True).transform
    inverse=Transformer.from_crs(crs,"EPSG:4326",always_xy=True).transform
    extent=set_precision(box(*source["boundsProjectedM"]),PRECISION_M)
    coastline=[f for f in features if f["properties"]["kind"]=="coastline-line"]
    lines=[set_precision(transform(forward,shape(f["geometry"])),PRECISION_M) for f in coastline]
    if not lines or any(l.geom_type!="LineString" or not l.is_valid for l in lines):
        raise ValueError("Expected valid directed coastline lines")
    endpoints=[Point(q) for l in lines for q in (l.coords[0],l.coords[-1])
               if Point(q).distance(extent.boundary)<BOUNDARY_TOLERANCE_M]
    boundary=snap(extent.boundary,MultiPoint(endpoints),BOUNDARY_TOLERANCE_M) if endpoints else extent.boundary
    faces=list(polygonize(unary_union(lines+[boundary])))
    if not faces or unary_union(faces).symmetric_difference(extent).area>1e-4:
        raise ValueError("Coastline does not partition the entire pilot")
    votes=collections.defaultdict(collections.Counter)
    for l in lines:
        for a,b in zip(l.coords,l.coords[1:]):
            dx,dy=b[0]-a[0],b[1]-a[1]
            length=math.hypot(dx,dy)
            if length<BOUNDARY_TOLERANCE_M:
                continue
            x,y=(a[0]+b[0])/2,(a[1]+b[1])/2
            off=min(.1,length/10)
            for kind,sign in (("land",1),("sea",-1)):
                q=Point(x-sign*dy/length*off,y+sign*dx/length*off)
                hits=[i for i,f in enumerate(faces) if f.covers(q)]
                if len(hits)!=1:
                    raise ValueError("Unassigned or ambiguous coastline side")
                votes[hits[0]][kind]+=1
    if any(len(votes[i])!=1 for i in range(len(faces))):
        raise ValueError("Unclassified or conflicting coastline faces")
    land=unary_union([f for i,f in enumerate(faces) if votes[i]["land"]])
    sea=unary_union([f for i,f in enumerate(faces) if votes[i]["sea"]])
    water_features=[f for f in features if f["properties"]["kind"]=="water-area"]
    inland=unary_union([transform(forward,shape(f["geometry"])) for f in water_features]).intersection(land)
    if any(g.is_empty or not g.is_valid for g in (land,sea,inland)) or land.intersection(sea).area>1e-6:
        raise ValueError("Invalid classified masks")
    stats={"coastline_features":len(coastline),"faces":len(faces),"unassigned_side_samples":0,
           "coastal_land_km2":land.area/1e6,"sea_km2":sea.area/1e6,"mapped_inland_water_km2":inland.area/1e6,
           "uncovered_m2":unary_union([land,sea]).symmetric_difference(extent).area}
    out={"type":"FeatureCollection","features":[]}
    for kind,g in (("coastal-land",land),("sea",sea),("mapped-inland-water",inland)):
        wgs=transform(inverse,g)
        if not wgs.is_valid:
            raise ValueError("Output geographic geometry invalid")
        out["features"].append({"type":"Feature","properties":{"kind":kind},"geometry":mapping(wgs)})
    manifest={"schema_version":1,"entity_id":entity_id,"pilot":pilot,"status":"bounded_staging_only",
              "projection":p,"bounds_map_km":source["boundsMapKm"],"source":source,
              "source_feature_ids":[f["id"] for f in coastline+water_features],"source_sha256":validation["output"]["sha256"],
              "validation":stats,"method":"Directed coastline polygonization in Nordic LAEA metres; 1 mm precision; 1 cm boundary tolerance. WGS84 output. Inland water remains separate from sea.",
              "limitations":"OSM selected coastline and water polygons at the retained snapshot; not surveyed or complete beyond this pilot."}
    return out,manifest


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True,type=Path)
    a=p.parse_args()
    geo,manifest=compile_coast()
    a.out.mkdir(parents=True,exist_ok=True)
    target=a.out/"nuuk-coast-mask.geojson"
    target.write_text(json.dumps(geo,ensure_ascii=False,separators=(",",":"),allow_nan=False)+"\n",encoding="utf-8")
    manifest["output"]={"file":target.name,"bytes":target.stat().st_size,"sha256":hashlib.sha256(target.read_bytes()).hexdigest()}
    (a.out/"nuuk-coast-mask.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps(manifest["validation"],indent=2))
