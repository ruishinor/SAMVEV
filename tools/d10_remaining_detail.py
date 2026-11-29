"""Retry only outstanding D10 source groups using a smaller 1.92 km window.
Torshavn buildings/roads already exist in the official Faroese source candidate.
Do not reacquire Nuuk, Jan Mayen, or Klaksvik settlement packets.
"""
import argparse
import json
import math
from pathlib import Path

from d05_landcover import ROOT, PROJ, save_json
from r02_geographic_detail import osm_stage

TARGETS=[
    ("torshavn-water","territory:FO","Tórshavn","water"),
    ("klaksvik-water","territory:FO","Klaksvík","water"),
    ("longyearbyen-settlement","territory:NO-SV","Longyearbyen","settlement"),
]
SPAN=1.92

def main(out):
    overview=json.loads((ROOT/"data/prepared/d10/north-atlantic-overview.json").read_text())
    assert all(overview["projection"][k]==PROJ[k] for k in ("proj4","x0_km","y1_km"))
    report={"status":"bounded_staging_only","coverage":"Smaller independent 1.92 km source requests; not complete territory coverage.","pilots":[]}
    for key,eid,name,group in TARGETS:
        place=next(p for p in overview["places"] if p["entity_id"]==eid and p["name"]==name)
        x,y=place["xy"]
        l,t=math.floor(x/SPAN)*SPAN,math.floor(y/SPAN)*SPAN
        region={"id":key,"bounds":[l,t,l+SPAN,t+SPAN]}
        row={"id":key,"entity_id":eid,"group":group,"bounds_map_km":region["bounds"]}
        report["pilots"].append(row)
        try:
            osm_stage(pilot=key,region=region,output_root=out,extended=True,feature_group=group)
            row.update(status="prepared",validation=json.loads((out/"osm"/key/"validation.json").read_text()))
        except Exception as exc:
            row.update(status="unavailable",error=str(exc)[:500])
        save_json(out/"manifest.json",report)
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if not any(r["status"]=="prepared" for r in report["pilots"]):
        raise RuntimeError("No remaining source group recovered; see manifest")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    main(p.parse_args().out)
