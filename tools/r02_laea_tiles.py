"""R02: deterministic ODbL staging tiles using the W04 grid and clipping rules."""
import argparse
import collections
import gzip
import json
import math

from shapely.geometry import box, mapping, shape
from shapely.ops import transform

from r02_geographic_detail import OUT, TO_LAEA, metadata, canonical, write_gzip
from d05_landcover import REGIONS, CRS, bounds, digest, save_json
from w04_infrastructure import tile_indices, tile_parts, measure, SIZE, SPAN_KM

def compile_tiles(pilot, provider="osm"):
    region=REGIONS[pilot]
    extent=box(*bounds(region))
    left,bottom,right,top=extent.bounds
    nx,ny=round((right-left)/SIZE),round((top-bottom)/SIZE)
    tx,ty=(round(v/SPAN_KM) for v in region["bounds"][:2])
    if not math.isclose(nx*SIZE,right-left,abs_tol=1e-6) or not math.isclose(ny*SIZE,top-bottom,abs_tol=1e-6):
        raise ValueError("Pilot grid is not aligned")
    src=OUT/provider/pilot
    out=OUT/"laea"/provider/pilot
    val=json.loads((src/"validation.json").read_text())
    source=json.loads((src/"source.json").read_text())
    if source["boundsMapKm"]!=region["bounds"] or source["projection"]!=CRS:
        raise ValueError("Source grid mismatch")
    f=src/"features.geojson.gz"
    if metadata(f)!=val["output"] or metadata(src/"source.json")!=val["source"]:
        raise ValueError("Input hash mismatch")
    rows=json.loads(gzip.decompress(f.read_bytes()))["features"]
    if len(rows)!=val["features"]:
        raise ValueError("Source count mismatch")
    tiles=collections.defaultdict(list)
    ids=set()
    counts=collections.Counter()
    measures=collections.Counter()
    for row in rows:
        ident=row["id"]
        p=row["properties"]
        if ident in ids: raise ValueError("Duplicate ID")
        ids.add(ident)
        g=transform(TO_LAEA,shape(row["geometry"]))
        if not g.is_valid or not extent.buffer(0.01).covers(g):
            raise ValueError("Invalid source geometry")
        # Clip the negligible round-trip overhang without rounding coordinates.
        clipped=g.intersection(extent)
        from r02_geographic_detail import parts
        total=0
        for gp in parts(clipped,{g.geom_type}):
            for x,y in tile_indices(gp,extent,nx,ny):
                for part in tile_parts(gp,x,y,extent,nx,ny):
                    total+=measure(part)
                    tiles[x,y].append({"id":ident,"kind":p["kind"],"attrs":p,"geometry":mapping(part)})
        expected=measure(g)
        if not math.isclose(total,expected,rel_tol=1e-6,abs_tol=0.01):
            raise ValueError(f"Geometry measure mismatch: {ident}: {expected} != {total}")
        counts[p["kind"]]+=1
        measures[p["kind"]]+=expected
    if dict(counts)!=val["classes"]: raise ValueError("Source class mismatch")
    records=[]
    read_ids=set()
    fragments=collections.Counter()
    for y in range(ny):
        for x in range(nx):
            key=f"0-{tx+x}-{ty+y}"
            l,t=left+x*SIZE,top-y*SIZE
            tilebox=box(l,t-SIZE,l+SIZE,t)
            entries=sorted(tiles[x,y],key=lambda r:(r["id"],canonical(r["geometry"])))
            for i,r in enumerate(entries): r["part"]=i
            payload=canonical({"version":1,"key":key,"features":entries})
            import hashlib
            # Filename incorporates hash of actual compressed bytes.
            packed=gzip.compress(payload,compresslevel=6,mtime=0)
            sha=hashlib.sha256(packed).hexdigest()
            path=out/"tiles"/f"{key}-{sha[:12]}.json.gz"
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(packed)
            decoded=json.loads(gzip.decompress(path.read_bytes()))
            if decoded["key"]!=key or len(decoded["features"])!=len(entries):
                raise ValueError("Tile readback mismatch")
            for r in decoded["features"]:
                g=shape(r["geometry"])
                if g.is_empty or not g.is_valid or not tilebox.buffer(1e-6).covers(g):
                    raise ValueError("Invalid tile geometry")
                read_ids.add(r["id"])
                fragments[r["kind"]]+=1
            records.append({"key":key,"x":tx+x,"y":ty+y,"path":"tiles/"+path.name,
                "boundsProjectedM":list(tilebox.bounds),"features":len(entries),"bytes":len(packed),"sha256":digest(path)})
    if read_ids!=ids: raise ValueError("Lost source IDs")
    save_json(out/"index.json",{"version":1,"pilot":pilot,"source":source["source"],"licence":source["licence"],
        "licenceUrl":source["licenceUrl"],"attribution":source["attribution"],"snapshot":source["snapshot"],
        "input":metadata(f),"sourceManifest":metadata(src/"source.json"),"boundsMapKm":region["bounds"],
        "boundsProjectedM":list(extent.bounds),"projection":CRS,"coordinateUnits":"absolute LAEA metres east/north",
        "tileSpanKm":SPAN_KM,"uniqueSourceParts":dict(counts),"tileFragments":dict(fragments),
        "measures":dict(measures),"measureUnits":"polygon m2, line m, point count",
        "tileCount":len(records),"tileBytes":sum(t["bytes"] for t in records),
        "maxTileBytes":max(t["bytes"] for t in records),"tiles":records,
        "coverage":"Mapped source only; no blanket suppression of existing layers.",
        "validation":"Input hash, class count, grid, per-feature measure conservation, readback geometry and source IDs checked."})
    print(pilot,len(ids),sum(t["bytes"] for t in records),len(records))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("pilot",choices=["herning","aurland","oslo-lillestrom"])
    p.add_argument("--provider",choices=["osm","overture","nvdb"],default="osm")
    a=p.parse_args()
    compile_tiles(a.pilot,a.provider)
