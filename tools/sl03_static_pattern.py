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
    # Static line lookup; do not request estimated calls, tracking or live movements.
    lines=query("""query { lines(publicCodes:["F4"],transportModes:["rail"],first:10){ nodes{id name publicCode transportMode operator{id name}} pageInfo{hasNextPage} } }""",{})["lines"]
    if lines["pageInfo"]["hasNextPage"]: raise ValueError("line lookup truncated")
    print("LINE_IDS",json.dumps(lines,ensure_ascii=False))
    for line in lines["nodes"][:3]:
        patterns=query("""query($id:String!,$date:String!){line(id:$id){id name publicCode journeyPatterns{id name directionType quays(first:100){nodes{id name latitude longitude timeZone stopPlace{id name}} pageInfo{hasNextPage}} serviceJourneysForDate(date:$date){id publicCode}}}}""",{"id":line["id"],"date":DATE})["line"]["journeyPatterns"]
        if len(patterns)>60: raise ValueError("too many patterns")
        candidates=[]
        for p in patterns:
            stops=p["quays"]["nodes"]
            if p["quays"]["pageInfo"]["hasNextPage"]: continue
            names=[(s.get("stopPlace") or {}).get("name","").casefold() for s in stops]
            # Exact names, then separately check against independent retained station anchors.
            wanted=[("oslo s","oslo sentralstasjon"),("geilo","geilo stasjon"),("bergen","bergen stasjon")]
            idx=[[i for i,n in enumerate(names) if n in group] for group in wanted]
            if all(len(a)==1 for a in idx) and idx[0][0]<idx[1][0]<idx[2][0] and p["serviceJourneysForDate"]:
                candidates.append(p)
        print("MATCHES",json.dumps([{"id":p["id"],"stops":len(p["quays"]["nodes"]),"trips":len(p["serviceJourneysForDate"])} for p in candidates]))
        for p in sorted(candidates,key=lambda p:p["id"])[:1]:
            sid=sorted(p["serviceJourneysForDate"],key=lambda j:j["id"])[0]["id"]
            result=query("""query($id:String!){serviceJourney(id:$id){id publicCode line{id name publicCode transportMode} operator{id name} journeyPattern{id directionType pointsOnLink{points length}} passingTimes{id arrival{time dayOffset} departure{time dayOffset} forBoarding forAlighting quay{id name latitude longitude timeZone stopPlace{id name}}}}}""",{"id":sid})
            j=result["serviceJourney"]
            print("RAIL",json.dumps({"id":j["id"],"line":j["line"],"pattern":j["journeyPattern"]["id"],"shape_points":(j["journeyPattern"]["pointsOnLink"] or {}).get("length"),"stops":[(x["quay"]["stopPlace"] or {}).get("name") for x in j["passingTimes"]]},ensure_ascii=False))
    # Coach: investigate line patterns rather than reacquiring the retained GTFS archive.
    bus=query("""query($id:String!,$date:String!){line(id:$id){id name publicCode journeyPatterns{id name quays(first:150){nodes{id name stopPlace{id name}} pageInfo{hasNextPage}} serviceJourneysForDate(date:$date){id}}}}""",{"id":"VYX:Line:31","date":DATE})["line"]
    if bus:
        print("COACH_PATTERNS",json.dumps([{"id":p["id"],"first":p["quays"]["nodes"][0]["name"] if p["quays"]["nodes"] else None,"last":p["quays"]["nodes"][-1]["name"] if p["quays"]["nodes"] else None,"trips":len(p["serviceJourneysForDate"]),"truncated":p["quays"]["pageInfo"]["hasNextPage"]} for p in bus["journeyPatterns"]],ensure_ascii=False))
    out={"schema_version":1,"source":URL,"retrieved_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"service_date":DATE,"licence":"NLOD 2.0","licence_url":"https://data.norge.no/nlod/en/2.0","attribution":"Entur AS; bounded static NeTEx-derived query responses extracted, no live data","receipts":receipts}
    payload=json.dumps(out,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
    if len(payload)>8*1024*1024: raise ValueError("receipt exceeds bound")
    pathlib.Path("sl03-rail-api-receipt.json").write_bytes(payload)
    print("RECEIPT",hashlib.sha256(payload).hexdigest(),len(payload))
if __name__=="__main__":main()
