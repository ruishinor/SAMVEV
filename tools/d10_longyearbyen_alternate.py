"""One bounded alternate-source attempt for Longyearbyen settlement detail."""
import argparse
import json
import math
from pathlib import Path
from d05_landcover import ROOT, save_json
from r02_geographic_detail import osm_stage

ENDPOINT="https://overpass.private.coffee/api/interpreter"
def main(out):
    overview=json.loads((ROOT/"data/prepared/d10/north-atlantic-overview.json").read_text())
    place=next(p for p in overview["places"] if p["entity_id"]=="territory:NO-SV" and p["name"]=="Longyearbyen")
    x,y=place["xy"];s=1.92;l,t=math.floor(x/s)*s,math.floor(y/s)*s
    rid="longyearbyen-settlement-alternate"
    region={"id":rid,"bounds":[l,t,l+s,t+s]}
    report={"endpoint":ENDPOINT,"id":rid,"bounds_map_km":region["bounds"]}
    try:
        osm_stage(pilot=rid,region=region,output_root=out,extended=True,feature_group="settlement",endpoint=ENDPOINT)
        report.update(status="prepared",validation=json.loads((out/"osm"/rid/"validation.json").read_text()))
    except Exception as exc:
        report.update(status="unavailable",error=str(exc)[:500])
    save_json(out/"manifest.json",report)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if report["status"]!="prepared":raise RuntimeError("Alternate source unavailable; no further automatic retries")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--out",required=True,type=Path);main(p.parse_args().out)
