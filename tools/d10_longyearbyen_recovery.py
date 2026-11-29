"""One bounded Longyearbyen map-API recovery and existing D10 compilation.
Source data and generated packets remain artifacts until reviewed and retained.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"tools"))
from r02_geographic_detail import osm_stage, OSM_MAP_URL
from tools.d10_detail_runtime import build

def recover(out):
    out.mkdir(parents=True,exist_ok=True)
    index=json.loads((ROOT/"web/data/territory-detail/index.json").read_text())
    pilot=next(r for r in index["details"] if r["id"]=="longyearbyen")
    region={"id":"longyearbyen-settlement","bounds":pilot["bounds"]}
    name=region["id"]
    folder=out/"source"/"osm"/name
    osm_stage(pilot=name,region=region,output_root=out/"source",extended=True,
              feature_group="settlement",endpoint=OSM_MAP_URL,map_api=True)
    build(out/"runtime",longyearbyen_source=folder)
    old=json.loads((ROOT/"web/data/territory-detail/longyearbyen.json").read_text())
    new=json.loads((out/"runtime/longyearbyen.json").read_text())
    assert old["masks"]==new["masks"] and old["bounds"]==new["bounds"]
    assert all(f in new["features"] for f in old["features"])
    added=[f for f in new["features"] if f not in old["features"]]
    assert {f["kind"] for f in added}=={"building-area","road-or-path"}
    assert len({f["id"] for f in new["features"]})==len(new["features"])
    assert (out/"runtime/longyearbyen.json").stat().st_size<=2*1024*1024
    for p in (out/"runtime").iterdir():
        if p.name not in {"index.json","longyearbyen.json"}:
            assert p.read_bytes()==(ROOT/"web/data/territory-detail"/p.name).read_bytes(),p.name
    print(json.dumps({"prior_features":len(old["features"]),"added":len(added),"status":"candidate-only"},indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    recover(p.parse_args().out)
