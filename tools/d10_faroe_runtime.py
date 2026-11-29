"""Publish existing Faroe LAEA staging tiles without reacquisition or geometry changes."""
from pathlib import Path
import argparse
import gzip
import hashlib
import io
import json
import shutil
from shapely.geometry import shape, box

ROOT=Path(__file__).resolve().parents[1]
STAGE=ROOT/"data/prepared/faroe/laea"
OUT=ROOT/"web/terrain/territories/faroe"
LAYERS={"islands":"Polygon","settlements":"Point","buildings":"Polygon","roads":"LineString"}

def publish(check=False):
    for layer,kind in LAYERS.items():
        src=STAGE/layer
        dst=OUT/layer
        source_index=(src/"index.json").read_bytes()
        d=json.loads(source_index)
        assert d["source"]=="Umhvørvisstovan" and d["replacementCoverage"] is False
        staging_blob=hashlib.sha1(b"blob "+str(len(source_index)).encode()+b"\0"+source_index).hexdigest()
        tiles=[]
        for t in d["tiles"]:
            if not t["features"]:
                continue
            raw=(src/t["path"]).read_bytes()
            assert len(raw)==t["bytes"] and hashlib.sha256(raw).hexdigest()==t["sha256"]
            assert len(raw)<=2*1024*1024
            with gzip.GzipFile(fileobj=io.BytesIO(raw)) as gz:
                decoded=gz.read(32*1024*1024+1)
            assert len(decoded)<=32*1024*1024
            payload=json.loads(decoded)
            assert payload["version"]==1 and payload["key"]==t["key"] and len(payload["features"])==t["features"]
            extent=box(*t["boundsProjectedM"]).buffer(1e-6)
            for feat in payload["features"]:
                assert feat["id"].startswith("us:"+layer+":")
                g=shape(feat["geometry"])
                assert g.geom_type==kind and g.is_valid and not g.is_empty and extent.covers(g)
            rel="tiles/"+t["key"]+"-"+t["sha256"][:12]+".bin"
            target=dst/rel
            if check:
                assert target.read_bytes()==raw, target
            else:
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(src/t["path"],target)
            tiles.append(dict(t,level=0,path=rel))
        out=dict(d,tiles=tiles,tileCount=len(tiles),tileBytes=sum(t["bytes"] for t in tiles),
            maxTileBytes=max(t["bytes"] for t in tiles),tileFragments=sum(t["features"] for t in tiles),
            runtimeFormat="faroe-source-v1",stagingIndexBlob=staging_blob)
        if check:
            assert json.loads((dst/"index.json").read_text(encoding="utf-8"))==out
            assert set((dst/"tiles").glob("*.bin"))=={dst/t["path"] for t in tiles}
        else:
            (dst/"index.json").write_text(json.dumps(out,ensure_ascii=False,allow_nan=False,separators=(",",":"))+"\n",encoding="utf-8")
        print(layer,len(tiles),out["tileBytes"],out["maxTileBytes"],out["tileFragments"])

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check",action="store_true")
    publish(p.parse_args().check)
