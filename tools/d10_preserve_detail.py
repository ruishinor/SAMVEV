"""Retain and check the exact inspected D10 detailed recovery archive."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"data/prepared/d10/acquired/detail-recovery"
ARCHIVE_ID=15290893078
RUN_ID=46213720185
ARCHIVE_SHA="4d60cb3e4b19f81d87302b968942d906582fecef4113020c09e097ce4108ae73"
GROUPS=("faroe-klaksvik-settlement","greenland-nuuk-settlement","greenland-nuuk-water","svalbard-longyearbyen-water")
MEMBERS={"manifest.json"}|{f"osm/{g}/{f}" for g in GROUPS for f in ("source.json","source.osm.gz","features.geojson.gz","validation.json")}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def preserve(path):
    raw=path.read_bytes()
    if len(raw)>5_000_000 or digest(raw)!=ARCHIVE_SHA:
        raise ValueError("Archive digest or size differs")
    files=[]
    with ZipFile(path) as z:
        if len(z.infolist())!=len(MEMBERS) or set(z.namelist())!=MEMBERS:
            raise ValueError("Unexpected archive members")
        if sum(i.file_size for i in z.infolist())>10_000_000:
            raise ValueError("Expanded archive exceeds cap")
        for name in sorted(MEMBERS):
            data=z.read(name)
            target=OUT/name
            if target.exists() and target.read_bytes()!=data:
                raise ValueError(f"Refusing to overwrite different source: {name}")
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(data)
            files.append({"path":name,"bytes":len(data),"sha256":digest(data)})
    (OUT/"retention.json").write_text(json.dumps({"artifact_id":ARCHIVE_ID,"run_id":RUN_ID,
        "archive_sha256":ARCHIVE_SHA,"files":files},indent=2,sort_keys=True)+"\n",encoding="utf-8")


def check():
    record=json.loads((OUT/"retention.json").read_text())
    if (record["artifact_id"],record["run_id"],record["archive_sha256"])!=(ARCHIVE_ID,RUN_ID,ARCHIVE_SHA):
        raise ValueError("Archive identity differs")
    if {f["path"] for f in record["files"]}!=MEMBERS or len(record["files"])!=len(MEMBERS):
        raise ValueError("Retained file inventory differs")
    for f in record["files"]:
        raw=(OUT/f["path"]).read_bytes()
        if len(raw)!=f["bytes"] or digest(raw)!=f["sha256"]:
            raise ValueError(f"Retained asset differs: {f['path']}")
    print(f"Verified {len(MEMBERS)} retained detail files")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archive",type=Path)
    a=p.parse_args()
    if a.archive: preserve(a.archive)
    check()
