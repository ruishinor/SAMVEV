"""Retain the exact inspected Longyearbyen source artifact and extend only its existing D10 packet."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
from shapely.geometry import shape, box
from pipeline.core.geo import Frame
from tools.d10_detail_runtime import source_features, write

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"data/prepared/d10/acquired/longyearbyen-settlement"
OUT=ROOT/"web/data/territory-detail"
PREFIX="source/osm/longyearbyen-settlement/"
FILES={"source.json","source.osm.gz","features.geojson.gz","validation.json"}
ARCHIVE_SHA="c8727a921139d8e359ef141d72450d79b78400c72948a9bd5438cf412ab1cfa0"
BASE_SHA="b8b58e3f63ffc25ad931ad1ba97b202f207f84b5f89cef6f69b3363232567ebd"

def sha(raw): return hashlib.sha256(raw).hexdigest()
def read(p): return json.loads(p.read_bytes())

def retain(archive):
    raw=archive.read_bytes()
    if len(raw)!=1212287 or sha(raw)!=ARCHIVE_SHA: raise ValueError("Artifact identity differs")
    SOURCE.mkdir(parents=True,exist_ok=True)
    with ZipFile(archive) as z:
        wanted={PREFIX+n for n in FILES}
        if not wanted<=set(z.namelist()) or len(z.namelist())!=len(set(z.namelist())): raise ValueError("Unexpected artifact inventory")
        for name in sorted(FILES):
            i=z.getinfo(PREFIX+name)
            if i.file_size>4*1024*1024: raise ValueError("Source member exceeds cap")
            data=z.read(i);p=SOURCE/name
            if p.exists() and p.read_bytes()!=data: raise ValueError("Existing source differs")
            p.write_bytes(data)
    source=read(SOURCE/"source.json"); v=read(SOURCE/"validation.json")
    for name,d in [("source.osm.gz",source["retainedSource"]),("features.geojson.gz",v["output"]),("source.json",v["source"])]:
        raw=(SOURCE/name).read_bytes()
        if len(raw)!=d["bytes"] or sha(raw)!=d["sha256"]: raise ValueError("Source digest differs")
    if source["source"]!="OpenStreetMap contributors" or source["licence"]!="ODbL 1.0" or source["endpoint"]!="https://api.openstreetmap.org/api/0.6/map":
        raise ValueError("Source contract differs")
    if v["features"]!=973 or v["classes"]!={"building-area":653,"road-or-path":320} or v["rejected"] or v["repaired"]: raise ValueError("Acquisition receipt differs")
    with gzip.open(SOURCE/"features.geojson.gz","rb") as f: raw=f.read(16*1024*1024+1)
    if len(raw)>16*1024*1024: raise ValueError("Decoded feature cap")
    fs=json.loads(raw)["features"]
    if len(fs)!=973 or len({f["id"] for f in fs})!=973 or any(not shape(f["geometry"]).is_valid for f in fs): raise ValueError("Source geometry inventory differs")
    idx=read(OUT/"index.json");entry=next(r for r in idx["details"] if r["id"]=="longyearbyen")
    packet=OUT/"longyearbyen.json"; before=packet.read_bytes()
    if sha(before)!=BASE_SHA or entry["packet"]["sha256"]!=BASE_SHA or entry["packet"]["bytes"]!=len(before): raise ValueError("Existing water-only packet changed")
    base=json.loads(before)
    if base["bounds"]!=source["boundsMapKm"] or len(base["features"])!=32: raise ValueError("Pilot extent or water inventory differs")
    dry=shape(base["masks"]["coastal-land"]).difference(shape(base["masks"]["mapped-inland-water"]))
    projection=idx["projection"];frame=Frame(projection["x0_km"],projection["y1_km"])
    features,_,_=source_features(SOURCE,frame,dry)
    if not features or {f["kind"] for f in features}!={"building-area","road-or-path"}: raise ValueError("Settlement classes missing")
    extent=box(*base["bounds"])
    for f in features:
        g=shape(f["geometry"])
        if not g.is_valid or not extent.buffer(1e-8).covers(g) or not dry.buffer(1e-8).covers(g): raise ValueError("Settlement escapes retained dry-land mask")
    all_features=base["features"]+features
    if len({f["id"] for f in all_features})!=len(all_features): raise ValueError("Duplicate runtime ID")
    data={**base,"features":all_features,"snapshots":base["snapshots"]+[source["snapshot"]],
          "settlement_source":{"retrieved_utc":source["snapshot"],"time_basis":source["snapshotBasis"],"source_sha256":v["output"]["sha256"],"source_counts":v["classes"],"runtime_counts":dict(Counter(f["kind"] for f in features)),"limitations":"Selected mapped buildings and ordinary surface roads/paths; clipped to retained dry land; not a complete inventory, routing or operational status."}}
    desc=write(packet,data)
    if desc["bytes"]>2*1024*1024: raise ValueError("Runtime packet size cap")
    entry["features"]=len(all_features);entry["packet"]=desc
    write(OUT/"index.json",idx)
    receipt={"artifact_id":15332955028,"run_id":46317405425,"archive_sha256":ARCHIVE_SHA,"water_only_packet_sha256":BASE_SHA,
             "files":[{"file":n,"sha256":sha((SOURCE/n).read_bytes()),"bytes":(SOURCE/n).stat().st_size} for n in sorted(FILES)],
             "source_counts":v["classes"],"runtime_counts":data["settlement_source"]["runtime_counts"],"prior_features":32,"packet":desc}
    write(SOURCE/"retention.json",receipt)
    print(json.dumps(receipt,indent=2))

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--archive",required=True,type=Path);retain(p.parse_args().archive)
