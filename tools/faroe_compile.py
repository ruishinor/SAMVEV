"""Compile verified Faroese vector sources to the existing absolute LAEA staging tiles.

The original grid may have negative x tile indices west of the original map.
Do not register these indexes in runtime before D10 supports that geography.
"""
import collections
import gzip
import hashlib
import json
import math
from shapely.geometry import box, shape, mapping
from shapely.ops import transform
from faroe_acquire import OUT, T, L, B, R, N, x0, y0, CRS, canonical, store
from w04_infrastructure import tile_indices, tile_parts, measure, SIZE

def explode(g):
    if g.is_empty:
        return
    if g.geom_type in ("Polygon","LineString","Point"):
        yield g
    elif hasattr(g,"geoms"):
        for child in g.geoms:
            yield from explode(child)

def compile_layer(key):
    src=OUT/key
    manifest=json.loads((src/"manifest.json").read_bytes())
    payload=manifest["payload"]
    raw=(src/payload["file"]).read_bytes()
    if len(raw)!=payload["bytes"] or hashlib.sha256(raw).hexdigest()!=payload["sha256"]:
        raise ValueError("source digest mismatch")
    rows=json.loads(gzip.decompress(raw))["features"]
    if len(rows)!=manifest["sourceIds"]:
        raise ValueError("source count mismatch")
    extent=box(L,B,R,N)
    nx,ny=round((R-L)/SIZE),round((N-B)/SIZE)
    tx,ty=round((L-x0)/SIZE),round((y0-N)/SIZE)
    tile=collections.defaultdict(list)
    ids=set()
    outside=[]
    roles={"islands":"island-area","settlements":"settlement-point","buildings":"building-area","roads":"mapped-road-feature"}
    allowed={"islands":"Polygon","settlements":"Point","buildings":"Polygon","roads":"LineString"}
    for f in rows:
        ident=f["id"]
        if ident in ids:
            raise ValueError("duplicate source ID")
        original=transform(T.transform,shape(f["geometry"]))
        if not original.is_valid:
            raise ValueError(f"invalid projected geometry {ident}")
        parts=[p for p in explode(original.intersection(extent)) if p.geom_type==allowed[key]]
        if not parts:
            outside.append(ident)
            continue
        ids.add(ident)
        for p in parts:
            total=0.0
            for x,y in tile_indices(p,extent,nx,ny):
                for piece in tile_parts(p,x,y,extent,nx,ny):
                    if not piece.is_valid or piece.is_empty:
                        raise ValueError("invalid tile fragment")
                    total+=measure(piece)
                    tile[x,y].append({"id":ident,"kind":roles[key],"attrs":f["properties"],"geometry":mapping(piece)})
            if not math.isclose(total,measure(p),rel_tol=1e-6,abs_tol=0.01):
                raise ValueError(f"measure mismatch {ident}")
    if len(ids)+len(outside)!=len(rows):
        raise ValueError("source inventory mismatch")
    out=OUT/"laea"/key
    records=[]
    decoded_ids=set()
    for y in range(ny):
        for x in range(nx):
            xx,yy=tx+x,ty+y
            k=f"0-{xx}-{yy}"
            entries=sorted(tile[x,y],key=lambda f:(f["id"],canonical(f["geometry"])))
            for i,f in enumerate(entries):
                f["part"]=i
            raw=canonical({"version":1,"key":k,"features":entries})
            packed=gzip.compress(raw,compresslevel=6,mtime=0)
            if len(raw)>32*1024*1024 or len(packed)>2*1024*1024:
                raise ValueError(f"tile exceeds staging budget {k}")
            digest=hashlib.sha256(packed).hexdigest()
            path=out/"tiles"/f"{k}-{digest[:12]}.json.gz"
            meta=store(path,packed)
            tilebox=box(L+x*SIZE,N-(y+1)*SIZE,L+(x+1)*SIZE,N-y*SIZE)
            decoded=json.loads(gzip.decompress(path.read_bytes()))
            if decoded["key"]!=k or len(decoded["features"])!=len(entries):
                raise ValueError("tile readback mismatch")
            for f in decoded["features"]:
                g=shape(f["geometry"])
                if not g.is_valid or not tilebox.buffer(1e-6).covers(g):
                    raise ValueError("tile extent or geometry mismatch")
                decoded_ids.add(f["id"])
            records.append({"key":k,"x":xx,"y":yy,"path":"tiles/"+path.name,"boundsProjectedM":list(tilebox.bounds),
                            "features":len(entries),"bytes":meta["bytes"],"sha256":meta["sha256"]})
    if decoded_ids!=ids:
        raise ValueError("source ID readback mismatch")
    index={"version":1,"pilot":"faroe","layer":key,"projection":CRS,"coordinateUnits":"absolute LAEA metres east/north",
           "tileSpanKm":SIZE/1000,"boundsProjectedM":[L,B,R,N],"boundsMapKm":[(L-x0)/1000,(y0-N)/1000,(R-x0)/1000,(y0-B)/1000],
           "source":manifest["source"],"dataset":manifest["dataset"],"terms":manifest["terms"],
           "snapshot":manifest["downloadedUtc"],"input":payload,"sourceManifestSha256":hashlib.sha256((src/"manifest.json").read_bytes()).hexdigest(),
           "sourceParts":len(ids),"outsideProjectedClip":outside,"tileCount":len(records),"tileBytes":sum(t["bytes"] for t in records),
           "maxTileBytes":max(t["bytes"] for t in records),"tileFragments":sum(t["features"] for t in records),
           "replacementCoverage":False,"tiles":records,"validation":"source hashes, ID counts, geometry, per-part clipped measure and tile readback"}
    store(out/"index.json",canonical(index))
    return {k:index[k] for k in ("sourceParts","tileCount","tileBytes","maxTileBytes","tileFragments")}

def main():
    report={"layers":{},"blockers":{}}
    for key in ("islands","settlements","buildings","roads"):
        try:
            report["layers"][key]=compile_layer(key)
        except Exception as e:
            report["blockers"][key]=str(e)
    store(OUT/"compile.json",canonical(report))
    print(json.dumps(report,ensure_ascii=False,indent=2))
    if not report["layers"]:
        raise SystemExit("no compiled layers")

if __name__=="__main__":
    main()
