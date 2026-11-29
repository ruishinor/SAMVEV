"""Preserve the exact independently inspected water-recovery snapshot."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"data/prepared/d10/acquired/remaining-water"
SHA="551cc362d8985e84568addb39b2878b93439b9f0fe8cfef40e66a8f5a954346b"
MEMBERS={"manifest.json"}|{f"osm/{g}/{n}" for g in ("torshavn-water","klaksvik-water") for n in ("features.geojson.gz","source.json","source.osm.gz","validation.json")}

def digest(data): return hashlib.sha256(data).hexdigest()

def preserve(path):
    raw=path.read_bytes()
    if digest(raw)!=SHA or len(raw)>1_000_000: raise ValueError("Archive identity differs")
    files=[]
    with ZipFile(path) as z:
        if len(z.namelist())!=len(MEMBERS) or set(z.namelist())!=MEMBERS: raise ValueError("Archive members differ")
        if sum(i.file_size for i in z.infolist())>4_000_000: raise ValueError("Expanded archive too large")
        for name in sorted(MEMBERS):
            raw=z.read(name);p=OUT/name
            if p.exists() and p.read_bytes()!=raw:raise ValueError("Existing source differs")
            p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
            files.append({"path":name,"bytes":len(raw),"sha256":digest(raw)})
    (OUT/"retention.json").write_text(json.dumps({"run_id":46218226626,"artifact_id":15292962345,"archive_sha256":SHA,"files":files},indent=2,sort_keys=True)+"\n")

def check():
    m=json.loads((OUT/"retention.json").read_text())
    assert (m["run_id"],m["artifact_id"],m["archive_sha256"])==(46218226626,15292962345,SHA)
    assert len(m["files"])==len(MEMBERS) and {r["path"] for r in m["files"]}==MEMBERS
    for r in m["files"]:
        data=(OUT/r["path"]).read_bytes()
        assert len(data)==r["bytes"] and digest(data)==r["sha256"]
    print(f"Verified {len(MEMBERS)} retained water files")

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--archive",type=Path)
    a=p.parse_args()
    if a.archive:preserve(a.archive)
    check()
