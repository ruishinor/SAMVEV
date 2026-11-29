"""Source-specific additions to the existing transport packet. Danish processor remains unchanged."""
import copy
import csv
import hashlib
import io
import json
from pathlib import Path
from urllib.request import Request, urlopen
from ..core.paths import ROOT, RAW, WEB_DATA
from .transport_p6 import extend_p6, verify_p6, fetch_p6

MANIFEST = ROOT / "data/prepared/m4/transport-expansion.json"
CACHE = RAW / "m4-transport"
DANISH = {"FLYV33", "FLYV34", "SKIB31", "SKIB32"}
EXTRA = {"TRAFIKANALYS-2025-6-T3.1", "TRAFIKANALYS-2025-6-T3.3", "SSB-13300", "SKIB32-CORRIDORS"}

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def require(condition, message):
    if not condition:
        raise ValueError(message)

def danish_only(packet):
    flows = [f for f in packet["flows"] if f["table"] in DANISH]
    used = {f[k] for f in flows for k in ("origin", "destination")}
    return {"schema": packet["schema"], "period": packet["period"],
            "nodes": {k: n for k, n in packet["nodes"].items() if k in used},
            "flows": flows, "tables": {k: v for k, v in packet["tables"].items() if k in DANISH},
            "audit": {k: v for k, v in packet["audit"].items() if k in DANISH}, "files": packet["files"]}

def extend(base, cities=None, manifest=None, infrastructure=None, states=None):
    m = load(MANIFEST) if manifest is None else manifest
    infra = load(WEB_DATA / "infrastructure.json") if infrastructure is None else infrastructure
    cities = load(WEB_DATA / "cities.json") if cities is None else cities
    states = load(WEB_DATA / "states.json") if states is None else states
    city_country = {c["id"]: c["country"] for c in cities}
    county_ids = {s["fips"] for s in states if s["country"] == "NO"}
    require(base["period"] == m["period"] == "2024" and set(base["tables"]) == DANISH and set(m["tables"]) == EXTRA, "transport source contract")
    p = copy.deepcopy(base)
    airports = {n["id"]: n for n in infra["airports"]}
    ports = {n["id"]: n for n in infra["ports"]}
    def add(key, node):
        p["nodes"].setdefault(key, node)
        return key
    def airport(code):
        n = airports[code]
        require(city_country.get(n["cbsa"]) == n["country"], "airport municipality mismatch")
        return add("airport:" + code, dict(name=n["name"], kind="airport", city=n["cbsa"], x=n["x"], y=n["y"], country=n["country"]))
    def port(name):
        spec = m["ferry"]["ports"][name]
        n = ports.get(spec["id"].split(":")[1])
        node = dict(name=n["name"], kind="port", city=n["cbsa"], x=n["x"], y=n["y"], country=n["country"]) if n else dict(name=name, kind="port", city=spec["city"], country=spec["country"])
        require(city_country.get(node["city"]) == node["country"], "port municipality mismatch")
        return add(spec["id"], node)
    def flow(table, key, a, b, value, unit, directed, category, **extra):
        require(type(value) is int and value >= 0 and (value > 0 or category == "rail"), "invalid transport value")
        p["flows"].append(dict(id=table+":"+key, origin=a, destination=b, value=value, unit=unit, directed=directed, category=category, table=table, **extra))
    seen = {tuple(sorted((f["origin"], f["destination"]))) for f in base["flows"] if f["category"] == "aviation" and f["origin"].startswith("airport:") and f["destination"].startswith("airport:")}
    count = {t: 0 for t in EXTRA if t.startswith("TRAFIK")}
    for t, label, x, y, v in m["aviation"]:
        a, b = airport(x), airport(y)
        pair = tuple(sorted((a,b)))
        require(t in count and pair not in seen and a != b and label, "duplicate or invalid aviation pair")
        countries = {airports[x]["country"], airports[y]["country"]}
        require(countries == {"SE"} if t.endswith("T3.1") else "SE" in countries and len(countries) == 2, "aviation geography")
        seen.add(pair); count[t] += 1
        flow(t, f"{x}:{y}:2024", a, b, v, "passengers", False, "aviation")
    require(count == {"TRAFIKANALYS-2025-6-T3.1":10, "TRAFIKANALYS-2025-6-T3.3":2}, "aviation coverage")
    rail = m["rail"]
    ms = rail["members"]
    require(len(ms) == 15 and {x["state"] for x in ms} == county_ids and len({x["state"] for x in ms}) == 15, "rail county correspondence")
    for i in range(1,7):
        region = [x for x in ms if x["region"] == str(i)]
        require(region and len({x["name"] for x in region}) == 1, "rail region definition")
        add("region:SSB106-2020-"+str(i), dict(name=region[0]["name"], kind="region", country="NO", members=[dict(state=x["state"],name=x["county"]) for x in region]))
    mat = rail["matrix"]; vals = rail["values"]
    require(len(mat)==6 and all(len(row)==6 for row in mat) and len(vals)==49, "rail dimensions")
    require(all(sum(row)==vals[(i+1)*7] for i,row in enumerate(mat)) and all(sum(row[j] for row in mat)==vals[j+1] for j in range(6)) and sum(map(sum,mat))==vals[0], "rail margins")
    for i,row in enumerate(mat):
        for j,v in enumerate(row):
            require(v==vals[(i+1)*7+j+1], "rail cell mismatch")
            flow("SSB-13300",f"FL{i+1}:TL{j+1}:2024",f"region:SSB106-2020-{i+1}",f"region:SSB106-2020-{j+1}",v,"passenger journeys",True,"rail")
    routes=m["ferry"]["routes"]; rows=m["ferry"]["rows"]
    require(len(rows)==8 and len({r[0] for r in rows})==8, "ferry selection")
    published=0; unavailable=0
    for code,label,passengers,freight in rows:
        if code not in routes:
            require(passengers in ("..","0") and freight in ("..","0"), "unexpected omitted ferry cell")
            unavailable+=2
            continue
        route=routes[code]
        require("-".join(route)==label, "ferry source route label")
        a=port(route[0])
        if len(route)==2:
            b=port(route[1]); extra={}
        else:
            nodes=[ports[m["ferry"]["ports"][n]["id"].split(":")[1]] for n in route[1:]]
            require(all(n["country"]=="NO" and city_country.get(n["cbsa"])=="NO" for n in nodes), "ferry group members")
            b=add("port_group:SKIB32-"+code,dict(name="–".join(route[1:])+" (service)",kind="port_group",country="NO",cities=[dict(city=n["cbsa"],name=label) for n,label in zip(nodes,route[1:])]))
            extra=dict(scope="service",source_label=label)
        for unit,raw in (("8005",passengers),("8065",freight)):
            require(raw.isdecimal() and int(raw)>0,"ferry value")
            flow("SKIB32-CORRIDORS",f"{code}:{unit}:2024",a,b,int(raw)*1000,"passenger movements" if unit=="8005" else "tonnes",False,"ferry" if unit=="8005" else "freight",**extra)
            published+=1
    require(published==10 and unavailable==6,"ferry coverage")
    p["tables"].update(m["tables"])
    p["audit"].update({t:{"published":n} for t,n in count.items()})
    p["audit"]["SSB-13300"]={"published":36,"reported_zero":sum(v==0 for row in mat for v in row),"total":vals[0]}
    p["audit"]["SKIB32-CORRIDORS"]={"requested":16,"published":published,"unavailable_or_zero":unavailable}
    p["source_receipts"]=copy.deepcopy(m["receipts"])
    extend_p6(p,city_country,ports)
    require(len({f["id"] for f in p["flows"]})==len(p["flows"]), "duplicate observation IDs")
    require({f[k] for f in p["flows"] for k in ("origin","destination")}==set(p["nodes"]), "orphan endpoint")
    return p

def verify_originals(cache=CACHE):
    m=load(MANIFEST)
    data={}
    for receipt in m["receipts"]:
        raw=(Path(cache)/receipt["file"]).read_bytes()
        require(len(raw)==receipt["bytes"] and hashlib.sha256(raw).hexdigest()==receipt["sha256"], "source receipt mismatch: "+receipt["file"])
        data[receipt["file"]]=raw
    rail=json.loads(data["ssb13300-2024.json"])
    require(rail["id"]==["Region1","Region2","ContentsCode","Tid"] and rail["size"]==[7,7,1,1] and rail["value"]==m["rail"]["values"], "rail raw data mismatch")
    require(rail["dimension"]["Tid"]["category"]["index"]=={"2024":0}, "rail raw year")
    corr=json.loads(data["klass106-county2024.json"])["correspondenceItems"]
    members=[dict(region=x["sourceCode"],name=x["sourceName"],state="NO-"+x["targetCode"],county=x["targetName"]) for x in corr if x["sourceCode"]!="9"]
    require(members==m["rail"]["members"],"raw county correspondence mismatch")
    rows=list(csv.DictReader(io.StringIO(data["skib32-corridors-2024.csv"].decode("utf-8-sig")),delimiter=";"))
    expected={(c,u,"2024"):v for c,_,p,f in m["ferry"]["rows"] for u,v in (("8005",p),("8065",f))}
    actual={(x["FÆRGE"],x["ENHED"],x["TID"]):x["INDHOLD"] for x in rows}
    require(len(rows)==len(expected) and actual==expected,"raw ferry cells mismatch")
    meta=json.loads(data["skib32-meta.json"])
    variables={v["id"]:{x["id"]:x["text"] for x in v["values"]} for v in meta["variables"]}
    require(meta["suppressedDataValue"]=="0" and all(variables["FÆRGE"][c]==label for c,label,_,_ in m["ferry"]["rows"]), "raw ferry metadata mismatch")
    # The two exact Trafikanalys PDF tables were independently extracted on Actions
    # run 46207003393; the pinned PDF hash guarantees those same publication bytes.
    return verify_p6(cache)

def fetch_originals(cache=CACHE):
    cache=Path(cache); cache.mkdir(parents=True,exist_ok=True)
    for r in load(MANIFEST)["receipts"]:
        target=cache/r["file"]
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest()==r["sha256"]:
            continue
        body=json.dumps(r["request"]).encode() if "request" in r else None
        headers={"User-Agent":"NordicCiv public statistical verification","Accept":"application/json" if r["file"].endswith(".json") else "*/*"}
        if body is not None: headers["Content-Type"]="application/json"
        with urlopen(Request(r["url"],data=body,headers=headers),timeout=60) as response:
            raw=response.read(r["bytes"]+1)
        require(len(raw)==r["bytes"] and hashlib.sha256(raw).hexdigest()==r["sha256"],"source changed: "+r["file"])
        target.write_bytes(raw)
    fetch_p6(cache)
    return verify_originals(cache)

if __name__=="__main__":
    fetch_originals()
    print("Verified M4 and P6 original-source receipts")
