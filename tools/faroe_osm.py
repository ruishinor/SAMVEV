"""Acquire explicit mapped bridges, quays, ports and ferry relations separately.
Keep OSM route members; no generated connection, straight-line approximation or
assertion of current services. Raw ODbL snapshot is not a compiled runtime layer.
"""
import json
import gzip
import datetime
import hashlib
from faroe_acquire import OUT,BBOX,fetch,canonical,store
from shapely.geometry import LineString, Point

def main():
    target=OUT/"osm"
    if (target/"manifest.json").exists():
        raise ValueError("OSM snapshot already retained")
    w,s,e,n=BBOX
    bb=f"{s},{w},{n},{e}"
    query=f"""[out:json][timeout:90];(
way[bridge][bridge!=no]({bb});
way[man_made~"^(pier|quay|bridge|breakwater)$"]({bb});
nwr[harbour]({bb});
nwr[amenity=ferry_terminal]({bb});
way[route=ferry]({bb});
relation[route=ferry]({bb});
);out body geom;"""
    url="https://overpass-api.de/api/interpreter"
    try:
        raw=fetch(url,{"data":query},cap=24*1024*1024)
        j=json.loads(raw)
        if j.get("remark") or not j.get("osm3s",{}).get("timestamp_osm_base"):
            raise ValueError("incomplete OSM response or missing timestamp")
        seen=set()
        kinds={}
        for el in j["elements"]:
            ident=(el["type"],el["id"])
            if ident in seen:
                raise ValueError("duplicate OSM ID")
            seen.add(ident)
            kinds[el["type"]]=kinds.get(el["type"],0)+1
            if el["type"]=="way":
                coords=[(p["lon"],p["lat"]) for p in el.get("geometry",[])]
                if len(coords)<2 or not LineString(coords).is_valid:
                    raise ValueError(f"invalid OSM way geometry {ident}")
            elif el["type"]=="node":
                if not Point(el["lon"],el["lat"]).is_valid:
                    raise ValueError(f"invalid OSM point {ident}")
            # Relation geometry/members preserved verbatim, not joined into a route.
        if not seen:
            raise ValueError("empty OSM result")
        meta=store(target/"source.json.gz",gzip.compress(raw,mtime=0))
        report={"source":"OpenStreetMap contributors","licence":"ODbL 1.0",
                "licenceUrl":"https://opendatacommons.org/licenses/odbl/1-0/","attribution":"© OpenStreetMap contributors",
                "attributionUrl":"https://www.openstreetmap.org/copyright","endpoint":url,"query":query,
                "snapshot":j["osm3s"]["timestamp_osm_base"],"downloadedUtc":datetime.datetime.now(datetime.timezone.utc).isoformat(),
                "bboxWgs84":BBOX,"counts":kinds,"sourceResponseSha256":hashlib.sha256(raw).hexdigest(),
                "sourceResponseBytes":len(raw),"payload":meta,"coverage":"Mapped selected objects only. Relation membership does not establish operational service; not joined, routed or compiled."}
        if gzip.decompress((target/meta["file"]).read_bytes())!=raw:
            raise ValueError("OSM readback mismatch")
        store(target/"manifest.json",canonical(report))
        print(json.dumps(report,ensure_ascii=False,indent=2))
    except Exception as e:
        store(target/"blocker.json",canonical({"endpoint":url,"query":query,"error":str(e)}))
        print(f"OSM source blocker: {e}")

if __name__=="__main__":
    main()
