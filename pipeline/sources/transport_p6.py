"""P6 domestic ferries, port-area passenger movements and regional employment estimates."""
import csv
import hashlib
import io
import json
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import Request, urlopen
from ..core.paths import ROOT

MANIFEST = ROOT / "data/prepared/m4/p6.json"

def load():
    return json.loads(MANIFEST.read_text(encoding="utf-8"))

def require(ok, message):
    if not ok:
        raise ValueError(message)

def extend_p6(p, city_country, ports):
    m = load()
    require(m["period"] == p["period"] == "2024", "P6 period")
    def add(key, node):
        p["nodes"].setdefault(key, node)
        return key
    def port(key):
        id, name, city = m["danish"]["ports"][key]
        require(city_country.get(city) == "DK", "P6 Danish municipality")
        n = ports.get(id.split(":")[1])
        node = dict(name=name, kind=id.split(":")[0], city=city, country="DK")
        if n and n.get("cbsa") == city:
            node.update(x=n["x"], y=n["y"])
        return add(id, node)
    def flow(table, key, a, b, value, unit, directed, category):
        require(type(value) is int and value > 0 and a != b, "P6 invalid flow")
        p["flows"].append(dict(id=table+":"+key, origin=a, destination=b,
            value=value, unit=unit, directed=directed, category=category, table=table))
    rows = m["danish"]["rows"]
    require(len(rows) == 12 and len({r[0] for r in rows}) == 12, "P6 ferry selection")
    original = {f["id"].split(":")[1] for f in p["flows"] if f["table"] == "SKIB31"}
    require(not original.intersection(r[0] for r in rows), "P6 overlapping Danish routes")
    published = 0
    for c, label, x, y, pax, freight in rows:
        require(bool(label) and all(type(v) is int and v >= 0 for v in (pax, freight)), "P6 ferry cells")
        a, b = port(x), port(y)
        for u, v, unit, cat in (("8005",pax,"passenger movements","ferry"),("8065",freight,"tonnes","freight")):
            if v:
                flow("SKIB31-P6",f"{c}:{u}:2024",a,b,v*1000,unit,False,cat)
                published += 1
    require(published == 23, "P6 Danish coverage")
    n = m["norwegian"]
    idx, vals = n["indices"], n["values"]
    require(n["id"] == ["Havn","LastetypFerge","Retning","ForbindFerge","ContentsCode","Tid"]
        and n["size"] == [6,1,2,2,1,4] and len(vals) == 96
        and idx["LastetypFerge"] == {"83":0} and idx["ContentsCode"] == {"Passasjerer":0}
        and idx["Tid"] == {f"2024K{i}":i-1 for i in range(1,5)}
        and all(type(v) is int and v >= 0 for v in vals), "P6 Norwegian quarterly dimensions")
    q = ports["NO_0NOTRF"]
    require(q["cbsa"] == "NO-3907" and q["country"] == "NO" and city_country[q["cbsa"]] == "NO", "P6 Sandefjord port")
    no = add("port:NO_0NOTRF",dict(name=q["name"],kind="port",city=q["cbsa"],x=q["x"],y=q["y"],country="NO"))
    se = add("port_area:SE02",dict(name="Sweden – North Sea ports",kind="port_area",country="SE"))
    reviewed = set()
    for direction, a, b in (("1",se,no),("2",no,se)):
        start = ((idx["Havn"]["NOTRF"]*2+idx["Retning"][direction])*2+idx["ForbindFerge"]["SE02"])*4
        cells = vals[start:start+4]
        require(len(cells)==4 and all(v>0 for v in cells), "P6 incomplete positive quarters")
        reviewed.update(range(start,start+4))
        flow("SSB-04225-SE",f"NOTRF:{direction}:SE02:2024",a,b,sum(cells),"passenger movements",True,"ferry")
    require(len(reviewed)==8 and all(v==0 for i,v in enumerate(vals) if i not in reviewed), "P6 unreviewed positive cells")
    p["tables"].update(m["tables"])
    p["audit"].update({"SKIB31-P6":{"requested":24,"published":23,"unavailable_or_zero":1},
        "SSB-04225-SE":{"requested_quarterly":96,"positive_quarterly":8,"reported_zero_quarterly":88,"published_annual":2}})
    p["source_receipts"].extend(m["receipts"][:3])

class ChartScripts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.active = False
        self.buffer = []
        self.configs = []
    def handle_starttag(self, tag, attrs):
        if tag == "script":
            self.active = True
            self.buffer = []
    def handle_data(self, data):
        if self.active:
            self.buffer.append(data)
    def handle_endtag(self, tag):
        if tag != "script" or not self.active:
            return
        self.active = False
        try:
            obj = json.loads("".join(self.buffer))
        except ValueError:
            return
        if isinstance(obj,dict) and obj.get("jsxPath") == "site/parts/highchart/Highchart":
            self.configs.extend(x["config"] for x in obj["props"]["highcharts"])

def verify_p6(cache):
    m = load()
    data = {}
    for r in m["receipts"]:
        raw = (Path(cache)/r["file"]).read_bytes()
        require(len(raw)==r["bytes"] and hashlib.sha256(raw).hexdigest()==r["sha256"], "P6 receipt mismatch: "+r["file"])
        data[r["file"]] = raw
    rows = list(csv.DictReader(io.StringIO(data["skib31-p6-2024.csv"].decode("utf-8-sig")),delimiter=";"))
    expected = {(c,u,"2024"):str(v) for c,_,_,_,p,f in m["danish"]["rows"] for u,v in (("8005",p),("8065",f))}
    actual = {(x["FÆRGE"],x["ENHED"],x["TID"]):x["INDHOLD"] for x in rows}
    require(len(rows)==len(expected) and actual==expected,"P6 raw Danish cells")
    n = json.loads(data["ssb04225-2024.json"])
    require(n["id"]==m["norwegian"]["id"] and n["size"]==m["norwegian"]["size"]
        and n["value"]==m["norwegian"]["values"]
        and {k:n["dimension"][k]["category"]["index"] for k in n["id"]}==m["norwegian"]["indices"],"P6 raw Norwegian cells")
    parser = ChartScripts()
    parser.feed(data["ssb-crossborder-article.html"].decode("utf-8"))
    c = m["commuting"]
    matches = [x for x in parser.configs if x.get("categories")==c["residence"]
        and [s["name"] for s in x.get("series",[])]==c["work"]]
    require(len(matches)==1 and [s["data"] for s in matches[0]["series"]]==c["matrix"]
        and sum(map(sum,c["matrix"]))==c["total"]==13263,"P6 original commuting chart")
    return True

def fetch_p6(cache):
    cache = Path(cache)
    cache.mkdir(parents=True, exist_ok=True)
    for r in load()["receipts"]:
        target = cache/r["file"]
        if target.exists() and hashlib.sha256(target.read_bytes()).hexdigest()==r["sha256"]:
            continue
        body = json.dumps(r["request"]).encode() if "request" in r else None
        headers = {"User-Agent":"NordicCiv public statistical verification","Accept":"application/json" if r["file"].endswith(".json") else "*/*"}
        if body is not None:
            headers["Content-Type"] = "application/json"
        with urlopen(Request(r["url"],data=body,headers=headers),timeout=60) as response:
            raw = response.read(r["bytes"]+1)
        require(len(raw)==r["bytes"] and hashlib.sha256(raw).hexdigest()==r["sha256"],"P6 source changed: "+r["file"])
        target.write_bytes(raw)
    return verify_p6(cache)
