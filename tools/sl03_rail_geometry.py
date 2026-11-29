"""Compile only the pinned public rail pattern into an optional visual sidecar.

The scenario graph and original coordinates are never written. The receipt is a
dated scheduled pattern, not a vehicle track. Uses native WGS84 and the shared
GRS80 LAEA parameters for simplification; browser projects via existing geo.js.
"""
import hashlib
import json
import math
import pathlib
import sys

from pyproj import Geod, Transformer
from shapely.geometry import LineString, Point
from shapely.ops import substring

ROOT=pathlib.Path(__file__).resolve().parents[1]
SHA="5d8e405ad948715d8968e782ee41fa13da7a6b566cb846791b86bf51bac353d7"
DATE="2026-12-01"
ID="s02a2-oslo-bergen-rail"
STOPS=["NSR:StopPlace:337","NSR:StopPlace:318","NSR:StopPlace:548"]
NODES=["station:oslo-s","station:geilo","station:bergen"]
EDGES=["rail:oslo-geilo","rail:geilo-bergen"]
CRS="+proj=laea +lat_0=63 +lon_0=15 +ellps=GRS80 +units=m"
def decode_polyline(encoded):
    if not isinstance(encoded,str) or len(encoded)>200000: raise ValueError("invalid polyline")
    pos=lat=lon=0
    out=[]
    while pos<len(encoded):
        vals=[]
        for _ in range(2):
            value=shift=0
            while True:
                if pos>=len(encoded) or shift>30: raise ValueError("truncated polyline")
                c=ord(encoded[pos])-63;pos+=1
                if not 0<=c<=63: raise ValueError("invalid polyline byte")
                value|=(c&31)<<shift;shift+=5
                if c<32:break
            vals.append(~(value>>1) if value&1 else value>>1)
        lat+=vals[0];lon+=vals[1]
        p=(lon/1e5,lat/1e5)
        if not (5<=p[0]<=11 and 59.5<=p[1]<=61):raise ValueError("outside scenario bounds")
        out.append(p)
        if len(out)>20000:raise ValueError("too many points")
    return out

def compile_packet(raw, scenario):
    if len(raw)>200000 or hashlib.sha256(raw).hexdigest()!=SHA: raise ValueError("receipt mismatch")
    source=json.loads(raw)
    if source["service_date"]!=DATE or scenario["id"]!=ID: raise ValueError("scope mismatch")
    j=next(r["data"]["serviceJourney"] for r in source["receipts"] if "serviceJourney" in r["data"])
    pattern=j["journeyPattern"]; shape=pattern["pointsOnLink"]
    if j["line"]["id"]!="VYG:Line:F4" or j["line"]["transportMode"]!="rail" or pattern["id"]!="VYG:JourneyPattern:F4-648":raise ValueError("line/pattern mismatch")
    dated=[e["node"] for r in source["receipts"] if "datedServiceJourneys" in r["data"] for e in r["data"]["datedServiceJourneys"]["edges"]]
    matches=[d for d in dated if d["operatingDay"]==DATE and d["tripAlteration"] in (None,"planned") and d["serviceJourney"]["id"]==j["id"] and d["journeyPattern"]["id"]==pattern["id"]]
    if len(matches)!=1:raise ValueError("dated membership mismatch")
    points=decode_polyline(shape["points"])
    if len(points)!=shape["length"] or len(points)<2:raise ValueError("shape count mismatch")
    forward=Transformer.from_crs("EPSG:4326",CRS,always_xy=True)
    inverse=Transformer.from_crs(CRS,"EPSG:4326",always_xy=True)
    line=LineString([forward.transform(*p) for p in points])
    if not line.is_valid or not 400000<line.length<600000:raise ValueError("unexpected geometry")
    calls=j["passingTimes"]; along=[]; offsets=[]
    prev_time=-1
    for call in calls:
        q=call["quay"]; p=Point(forward.transform(q["longitude"],q["latitude"]))
        offsets.append(line.distance(p));along.append(line.project(p))
        for kind in ("arrival","departure"):
            t=call[kind]
            if t and t["time"]:
                hh,mm,ss=map(int,t["time"].split(":"))
                seconds=86400*t["dayOffset"]+3600*hh+60*mm+ss
                if seconds<prev_time:raise ValueError("schedule order")
                prev_time=seconds
    if max(offsets)>25 or any(b<=a for a,b in zip(along,along[1:])):raise ValueError("stop alignment/order")
    ids=[c["quay"]["stopPlace"]["id"] for c in calls]
    idx=[ids.index(k) for k in STOPS]
    if any(ids.count(k)!=1 for k in STOPS) or not idx[0]<idx[1]<idx[2]:raise ValueError("station crosswalk")
    if idx[0]!=0 or idx[2]!=len(calls)-1:raise ValueError("unexpected endpoints")
    nodes={n["id"]:n for n in scenario["nodes"]}
    anchors={};control={}
    for node,i in zip(NODES,idx):
        q=calls[i]["quay"]; n=nodes[node]
        d=Geod(ellps="WGS84").inv(n["x"],n["y"],q["longitude"],q["latitude"])[2]
        if d>500:raise ValueError("independent anchor mismatch")
        control[node]=round(d,2)
        # Project onto source alignment, rather than adding invented connector geometry.
        p=line.interpolate(along[i]);anchors[node]=[round(v,6) for v in inverse.transform(p.x,p.y)]
    edges={}; lengths={}; total=0
    for k,i,a,b in zip(EDGES,range(2),NODES,NODES[1:]):
        e=next(e for e in scenario["edges"] if e["id"]==k)
        if (e["from"],e["to"])!=(a,b):raise ValueError("edge membership mismatch")
        segment=substring(line,along[idx[i]],along[idx[i+1]])
        simplified=segment.simplify(50,preserve_topology=False)
        if simplified.hausdorff_distance(segment)>50.01:raise ValueError("simplification error")
        coords=[[round(v,6) for v in inverse.transform(x,y)] for x,y in simplified.coords]
        coords[0]=anchors[a];coords[-1]=anchors[b]
        if not 2<=len(coords)<=2048:raise ValueError("segment size")
        total+=len(coords);edges[k]={"from":a,"to":b,"coordinates":coords}
        lengths[k]=round(segment.length,1)
    if total>2048:raise ValueError("packet point bound")
    return {"schema_version":1,"scenario_id":ID,"geometry_kind":"published_scheduled_service_pattern","coordinate_system":"EPSG:4326","source":{"publisher":"Entur AS","url":source["source"],"licence":"NLOD 2.0","licence_url":"https://data.norge.no/nlod/en/2.0","attribution":"Entur AS; decoded, split at existing scenario station anchors and simplified to 50 m in LAEA; no graph or schedule cost changes","receipt_sha256":SHA,"retrieved_utc":source["retrieved_utc"],"service_date":DATE,"timezone":"Europe/Oslo (Norwegian service day; quay timezone fields null)","line_id":j["line"]["id"],"journey_pattern_id":pattern["id"],"service_journey_id":j["id"],"dated_service_journey_id":matches[0]["id"]},"anchors":anchors,"edges":edges,"validation":{"source_points":len(points),"render_points":total,"stops":len(calls),"max_stop_offset_m":round(max(offsets),2),"independent_anchor_offsets_m":control,"source_length_m":round(line.length,1),"section_lengths_m":lengths,"simplification_tolerance_m":50},"limitations":["One dated scheduled east-to-west pattern; not recorded movement, complete infrastructure topology or reverse-direction service evidence.","The scenario is hypothetical and costs remain representative assumptions.","No verified coach alternative, transfer, frequency, demand or capacity."]}

def main():
    raw=pathlib.Path(sys.argv[1]).read_bytes()
    scenario=json.loads((ROOT/"web/js/ext/simulation"/(ID+".json")).read_text())
    packet=compile_packet(raw,scenario)
    payload=json.dumps(packet,ensure_ascii=False,sort_keys=True,separators=(",",":"))+"\n"
    if len(payload.encode())>65536:raise ValueError("packet byte bound")
    out=ROOT/"web/js/ext/simulation"/"geometry-oslo-bergen-rail.json"
    out.write_text(payload,encoding="utf-8")
    print("PACKET",hashlib.sha256(payload.encode()).hexdigest(),len(payload.encode()),json.dumps(packet["validation"],sort_keys=True))
if __name__=="__main__":main()
