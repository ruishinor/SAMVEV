"""Build the North Atlantic companion map from the pinned D10 staging packets."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from shapely.geometry import shape, mapping
from shapely import make_valid, union_all
from tools.d10_north_atlantic import ROOT, STAGING, EXPECTED, compile_staging, polygon_parts, read

OUT = ROOT / "web/data/north-atlantic.json"

def build():
    overview_path=STAGING/"north-atlantic-overview.json"
    pop_path=STAGING/"north-atlantic-population.json"
    env_path=STAGING/"acquired/environment/d10-environment-10m.json"
    overview=read(overview_path)
    pop=read(pop_path)
    env=read(env_path)
    assert env["status"]=="clipped_staging_only" and len(env["features"])==314
    assert all(f["entity_id"] in EXPECTED for f in env["features"])
    assert pop["schema_version"]==1 and len(pop["observations"])==26
    entities={e["id"]:e for e in overview["entities"]}
    sources={s["id"]:s for s in pop["sources"]}
    assert len(sources)==len(pop["sources"])
    for row in pop["observations"]:
        assert row["entity_id"] in EXPECTED and row["source_id"] in sources
        assert row["metric"]=="population" and row["unit"]=="persons"
        assert isinstance(row["value"],int) and not isinstance(row["value"],bool) and row["value"]>=0
        if row["geography"]!="territory_total":
            assert row.get("reporting_area_name") and row.get("geometry_link") is None
    assert {r["entity_id"] for r in pop["unavailable"]}=={"territory:NO-JM"}
    assert all(r["value"] is None for r in pop["unavailable"])
    for year in ("2025-01-01","2026-01-01"):
        rows=[r for r in pop["observations"] if r["entity_id"]=="territory:GL" and r["reference_date"]==year]
        assert sum(r["value"] for r in rows if r["geography"]!="territory_total")==next(r["value"] for r in rows if r["geography"]=="territory_total")
    sv=[r for r in pop["observations"] if r["entity_id"]=="territory:NO-SV"]
    assert sum(r["value"] for r in sv if r["geography"]!="territory_total")==next(r["value"] for r in sv if r["geography"]=="territory_total")
    land=[]
    for r in overview["land"]:
        g=union_all(polygon_parts(make_valid(shape(r["geometry"]))))
        assert g.is_valid and g.area>0
        land.append({**r,"bbox":list(g.bounds),"geometry":mapping(g)})
    # Keep the original 1:10m environmental snapshot; clip only effective Jan Mayen geometry.
    jm=next(r for r in land if r["entity_id"]=="territory:NO-JM")
    assert jm["source_publisher"]=="Norsk Polarinstitutt"
    mask=shape(jm["geometry"])
    features=[]
    mask_adjustments=[]
    for feature in env["features"]:
        if feature["entity_id"]!="territory:NO-JM":
            features.append(feature)
            continue
        original=shape(feature["geometry"])
        clipped=union_all(polygon_parts(make_valid(original.intersection(mask))))
        assert clipped.is_valid and not clipped.is_empty and clipped.area>0
        features.append({**feature,"geometry":mapping(clipped)})
        mask_adjustments.append({"entity_id":jm["entity_id"],"layer":feature["layer"],
                                 "source_area_km2":original.area,"runtime_area_km2":clipped.area,
                                 "land_source_id":jm["source_id"]})
    assert len(features)==314 and len(mask_adjustments)==1
    validation={**env["validation"],"runtime_land_mask_adjustments":mask_adjustments}
    return {"schema_version":1,"projection":overview["projection"],"entities":overview["entities"],
        "land":land,"places":overview["places"],"environment":features,
        "geometry_sources":overview["sources"]+env["sources"],"environment_validation":validation,
        "population":pop["observations"],"population_sources":pop["sources"],"unavailable":pop["unavailable"],
        "inputs":{p.relative_to(STAGING).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in (overview_path,pop_path,env_path)},
        "limitations":["Generalized Natural Earth coastlines except Jan Mayen (Norwegian Polar Institute J50); selected named locations.",
                       "1:10m mapped glaciated areas; this source has no retained lake polygons. Not current conditions or complete coverage.",
                       "Population is a manually transcribed publication snapshot with distinct statistical domains.",
                       "Separate overview raster and detailed pilot layers; no territorial hex grid, municipal polygons or simulation."]}

def split_packets(packet):
    keys=("land","places","environment","population","unavailable")
    ids=[r["entity_id"] for r in packet["land"]]
    manifest={k:v for k,v in packet.items() if k not in keys}
    manifest["coverage"]=ids
    manifest["bounds"]={r["entity_id"]:r["bbox"] for r in packet["land"]}
    manifest["place_index"]=[p for entity_id in ids for p in packet["places"] if p["entity_id"]==entity_id]
    files={OUT:manifest}
    for entity_id in ids:
        files[OUT.parent/"territories"/(entity_id.split(":")[1]+".json")]={
            "schema_version":1,"entity_id":entity_id,
            **{key:[r for r in packet[key] if r["entity_id"]==entity_id] for key in keys}}
    return files

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    for path,packet in split_packets(build()).items():
        if args.check:
            assert read(path)==json.loads(json.dumps(packet,allow_nan=False)), f"{path} differs from staged sources"
        else:
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(json.dumps(packet,ensure_ascii=False,allow_nan=False,separators=(",",":"),sort_keys=True)+"\n",encoding="utf-8",newline="\n")
        data=path.read_bytes()
        print(path.relative_to(ROOT),len(data),"bytes",hashlib.sha256(data).hexdigest())

if __name__=="__main__":
    main()
