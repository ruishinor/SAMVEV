"""Retain exact, inspected D10 runtime artifacts. Never fetch or alter sources."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT=Path(__file__).resolve().parents[1]
SPECS={
    "environment":{"artifact_id":15292388456,"run_id":46218917547,
        "archive_sha256":"0da0ec10b2093098ef44f9ef7a60140cc8dfd759aa2d6564ab82a120abcb9cae",
        "files":{"overview-FO.bin","overview-GL.bin","overview-NO-JM.bin","overview-NO-SV.bin",
                 "pilot-faroe-torshavn.bin","pilot-greenland-nuuk.bin","pilot-jan-mayen-interior.bin","pilot-svalbard-longyearbyen.bin"}},
    "detail":{"artifact_id":15292774295,"run_id":46219081767,
        "archive_sha256":"ce3ac296a6c5bf872ed5d4b36eb0d2dfba4cf72e0faf5d04d2d6dd61f636a605",
        "files":{"faroe-klaksvik-settlement.bin","greenland-nuuk-coast-mask.bin","greenland-nuuk-raster-mask.bin",
                 "greenland-nuuk-settlement.bin","greenland-nuuk-water.bin","svalbard-longyearbyen-water.bin"}}
}
def sha(b): return hashlib.sha256(b).hexdigest()
def retain(kind,archive):
    spec=SPECS[kind]
    raw=archive.read_bytes()
    if len(raw)>2_000_000 or sha(raw)!=spec["archive_sha256"]: raise ValueError("Archive differs")
    out=ROOT/"web/terrain/territories"/kind
    with ZipFile(archive) as z:
        expected=spec["files"]|{"index.json"}
        if set(z.namelist())!=expected or len(z.infolist())!=len(expected):
            raise ValueError("Unexpected members")
        if sum(e.file_size for e in z.infolist())>3_000_000: raise ValueError("Expanded archive cap")
        index=json.loads(z.read("index.json"))
        if index["version"]!=1 or index["status"]!="offline-runtime-candidate": raise ValueError("Invalid index")
        desc=index["packets"]+([index["nuuk_coast"],index["nuuk_raster_mask"]] if kind=="detail" else [])
        if {r["file"] for r in desc}!=spec["files"] or len(desc)!=len(spec["files"]):
            raise ValueError("Packet inventory differs")
        for r in desc:
            data=z.read(r["file"])
            if len(data)!=r["bytes"] or sha(data)!=r["sha256"]: raise ValueError("Packet digest differs")
            decoded=gzip.decompress(data)
            if len(decoded)!=r["decoded_bytes"] or len(decoded)>16*1024*1024: raise ValueError("Packet decoded size differs")
            if json.loads(decoded)["version"]!=1: raise ValueError("Packet schema differs")
        out.mkdir(parents=True,exist_ok=True)
        retained=[]
        for name in sorted(expected):
            data=z.read(name);target=out/name
            if target.exists() and target.read_bytes()!=data: raise ValueError("Refusing to overwrite differing packet")
            target.write_bytes(data);retained.append({"file":name,"bytes":len(data),"sha256":sha(data)})
        record={k:v for k,v in spec.items() if k!="files"}|{"kind":kind,"files":retained}
        (out/"retention.json").write_text(json.dumps(record,indent=2,sort_keys=True)+"\n",encoding="utf-8")
        print(kind, len(retained),sum(r["bytes"] for r in retained),spec["archive_sha256"])
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("kind",choices=SPECS);p.add_argument("archive",type=Path)
    a=p.parse_args();retain(a.kind,a.archive)
