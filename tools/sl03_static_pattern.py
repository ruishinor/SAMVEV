"""Bounded, offline snapshot of Entur static NeTEx-derived public schedules."""
import datetime as dt
import hashlib
import json
import pathlib
import urllib.request

URL="https://api.entur.io/transit-data/v1beta/graphql"
DATE="2026-12-01"
MAX=4*1024*1024
receipts=[]
def query(q,variables):
    body=json.dumps({"query":q,"variables":variables},sort_keys=True).encode()
    req=urllib.request.Request(URL,data=body,headers={"Content-Type":"application/json","ET-Client-Name":"nordicciv-offline-study"},method="POST")
    with urllib.request.urlopen(req,timeout=30) as r:
        if r.geturl()!=URL: raise ValueError("unexpected response origin")
        raw=r.read(MAX+1)
    if len(raw)>MAX: raise ValueError("response exceeds bound")
    response=json.loads(raw)
    if response.get("errors"): raise ValueError(str(response["errors"])[:1200])
    receipts.append({"query":q,"variables":variables,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"data":response["data"]})
    return response["data"]

def main():
    # Native line ID verified by the first bounded lookup (run 46302776175).
    for mode,line_id in (("rail","VYG:Line:F4"),("coach","VYX:Line:31")):
        dated=query("""query($lines:[String]!,$days:[String]!){datedServiceJourneys(first:50,lines:$lines,operatingDays:$days){edges{node{id operatingDay tripAlteration serviceJourney{id publicCode} journeyPattern{id quays(first:150){nodes{id name latitude longitude timeZone stopPlace{id name}} pageInfo{hasNextPage}}}}} pageInfo{hasNextPage endCursor}}}""",{"lines":[line_id],"days":[DATE]})["datedServiceJourneys"]
        if dated["pageInfo"]["hasNextPage"]: raise ValueError("dated query truncated")
        candidates=[]
        wanted=[("oslo s","oslo sentralstasjon"),("geilo","geilo stasjon"),("bergen","bergen stasjon")] if mode=="rail" else [("oslo bussterminal",),("bergen busstasjon",)]
        for d in [e["node"] for e in dated["edges"]]:
            if d["operatingDay"]!=DATE or d["tripAlteration"] not in (None,"planned"): continue
            p=d["journeyPattern"]
            if not p or p["quays"]["pageInfo"]["hasNextPage"]: continue
            names=[((s.get("stopPlace") or {}).get("name") or s.get("name") or "").casefold() for s in p["quays"]["nodes"]]
            idx=[[i for i,n in enumerate(names) if n in group] for group in wanted]
            if all(len(a)==1 for a in idx) and all(a[0]<b[0] for a,b in zip(idx,idx[1:])):
                candidates.append(d)
        print("DATED_MATCHES",mode,len(dated["nodes"]),len(candidates))
        for d in sorted(candidates,key=lambda d:d["id"])[:1]:
            sid=d["serviceJourney"]["id"]
            result=query("""query($id:String!){serviceJourney(id:$id){id publicCode line{id name publicCode transportMode} operator{id name} journeyPattern{id directionType pointsOnLink{points length}} passingTimes{id arrival{time dayOffset} departure{time dayOffset} forBoarding forAlighting quay{id name latitude longitude timeZone stopPlace{id name}}}}}""",{"id":sid})
            j=result["serviceJourney"]
            if not j or j["journeyPattern"]["id"]!=d["journeyPattern"]["id"]: raise ValueError("pattern mismatch")
            print("SAMPLE",mode,json.dumps({"dated_id":d["id"],"id":j["id"],"line":j["line"],"pattern":j["journeyPattern"]["id"],"shape_points":(j["journeyPattern"]["pointsOnLink"] or {}).get("length"),"stops":[(x["quay"]["stopPlace"] or {}).get("name") for x in j["passingTimes"]]},ensure_ascii=False))
    out={"schema_version":1,"source":URL,"retrieved_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"service_date":DATE,"licence":"NLOD 2.0","licence_url":"https://data.norge.no/nlod/en/2.0","attribution":"Entur AS; bounded static NeTEx-derived query responses extracted, no live data","receipts":receipts}
    payload=json.dumps(out,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
    if len(payload)>8*1024*1024: raise ValueError("receipt exceeds bound")
    pathlib.Path("sl03-rail-api-receipt.json").write_bytes(payload)
    print("RECEIPT",hashlib.sha256(payload).hexdigest(),len(payload))
if __name__=="__main__":main()
