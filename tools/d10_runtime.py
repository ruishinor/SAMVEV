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
    env_path=STAGING/"north-atlantic-environment-candidates.json"
    overview=read(overview_path)
    pop=read(pop_path)
    env=compile_staging()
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
    return {"schema_version":1,"projection":overview["projection"],"entities":overview["entities"],
        "land":land,"places":overview["places"],"environment":env["features"],
        "geometry_sources":overview["sources"]+env["sources"],"environment_validation":env["validation"],
        "population":pop["observations"],"population_sources":pop["sources"],"unavailable":pop["unavailable"],
        "inputs":{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (overview_path,pop_path,env_path)},
        "limitations":["Generalized Natural Earth coastlines and selected named locations.",
                       "Mapped glaciated area and lakes, not current conditions or complete coverage.",
                       "Population is a manually transcribed publication snapshot with distinct statistical domains.",
                       "No territorial elevation, hex grid, municipal polygons or simulation."]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    args=p.parse_args()
    data=(json.dumps(build(),ensure_ascii=False,allow_nan=False,separators=(",",":"),sort_keys=True)+"\n").encode("utf-8")
    if args.check:
        assert OUT.read_bytes()==data, "North Atlantic runtime packet differs from staged sources"
    else:
        OUT.write_bytes(data)
    print("North Atlantic packet:",len(data),"bytes",hashlib.sha256(data).hexdigest())

if __name__=="__main__":
    main()
