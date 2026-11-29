"""R02: independent, bounded alternative sources; no surface or runtime edits."""
import argparse
import collections
import datetime
import gzip
import json
import subprocess
from urllib.parse import urlencode, urlparse
from urllib.request import Request, urlopen
from urllib.error import HTTPError

from shapely import from_wkt, force_2d, make_valid
from shapely.geometry import box, shape, mapping
from shapely.ops import transform
from rasterio.warp import transform_bounds
from pyproj import Transformer
from d05_landcover import REGIONS, CRS, bounds, save_json
from r02_geographic_detail import OUT, TO_WGS, TO_LAEA, metadata, canonical, write_gzip, parts

RELEASE="2026-11-18.0"
NVDB="https://nvdbapiles.atlas.vegvesen.no/vegobjekter/api/v4/vegobjekter/"
LIMIT=64*1024*1024

def stage(pilot, provider):
    extent=box(*bounds(REGIONS[pilot]))
    bbox=transform_bounds(CRS,"EPSG:4326",*extent.bounds,densify_pts=41)
    out=OUT/provider/pilot
    out.mkdir(parents=True,exist_ok=True)
    report=out/"validation.json"
    if report.exists():
        val=json.loads(report.read_text())
        if metadata(out/"features.geojson.gz")!=val["output"] or metadata(out/"source.json")!=val["source"]:
            raise ValueError("Existing output hash mismatch")
        print("Existing verified",provider,pilot)
        return
    if provider=="overture":
        # OSM acquisition, if already successful, takes precedence: no duplicate source request.
        osm=OUT/"osm"/pilot/"validation.json"
        if osm.exists():
            print("OSM footprints already available",pilot)
            return
        tmp=out/"input.geojsonseq"
        command=["overturemaps","download","--release",RELEASE,"--bbox="+",".join(map(str,bbox)),
                 "--type=building","-f","geojsonseq","-o",str(tmp)]
        subprocess.run(command,check=True,timeout=300)
        if tmp.stat().st_size>LIMIT*4: raise ValueError("Bounded source exceeds cap")
        inputs=[]
        with tmp.open(encoding="utf-8") as f:
            for line in f:
                line=line.strip().lstrip("\x1e")
                if line:
                    feat=json.loads(line)
                    prop=feat.get("properties") or {}
                    oid=feat.get("id") or prop.get("id")
                    if not oid: raise ValueError("Missing GERS ID")
                    inputs.append((str(oid),"building-area",shape(feat["geometry"]),
                        {k:prop[k] for k in ("sources","class","subtype","version") if k in prop}))
        # Retain bounded downloaded geometry and provenance, without unrelated attributes.
        source={"source":"Overture Maps Foundation buildings","release":RELEASE,"licence":"ODbL 1.0",
                "licenceUrl":"https://opendatacommons.org/licenses/odbl/1-0/",
                "attribution":"© OpenStreetMap contributors, Overture Maps Foundation",
                "attributionUrl":"https://docs.overturemaps.org/attribution/",
                "command":command[:-1]+["input.geojsonseq"],"downloaded":metadata(tmp)}
    else:
        inputs=[]
        queries=[]
        # Native UTM33 avoids geographic axis-order ambiguity. EPSG:5973 has
        # ETRS89 / UTM33 horizontal coordinates and a vertical component.
        native_bbox=transform_bounds(CRS,"EPSG:25833",*extent.bounds,densify_pts=41)
        native_to_wgs=Transformer.from_crs("EPSG:25833","EPSG:4326",always_xy=True).transform
        for typ,kind in ((60,"bridge"),(581,"tunnel")):
            # srid applies to both bbox and geometry. Only geometry and version metadata requested.
            url=NVDB+str(typ)+"?"+urlencode([("kartutsnitt",",".join(map(str,native_bbox))),
                ("srid",5973),("inkluder","geometri,metadata"),("antall",500)])
            pages=set()
            while url:
                if len(pages)>=12 or url in pages: raise ValueError("NVDB page cap or loop")
                pages.add(url)
                u=urlparse(url)
                if u.scheme!="https" or u.netloc!="nvdbapiles.atlas.vegvesen.no" or u.path.rstrip("/")!=urlparse(NVDB+str(typ)).path:
                    raise ValueError("Unexpected NVDB pagination destination")
                try:
                    with urlopen(Request(url,headers={"X-Client":"NordicCiv-R02","Accept":"application/json"}),timeout=60) as response:
                        raw=response.read(LIMIT+1)
                except HTTPError as exc:
                    raise ValueError(f"NVDB HTTP {exc.code} for type {typ}, pilot {pilot}") from exc
                if len(raw)>LIMIT: raise ValueError("NVDB response exceeds cap")
                import hashlib
                j=json.loads(raw)
                rows=j["objekter"]
                if not isinstance(rows,list): raise ValueError("Unexpected NVDB response schema")
                queries.append({"url":url,"sha256":hashlib.sha256(raw).hexdigest(),"bytes":len(raw),"objects":len(rows)})
                for row in rows:
                    geom=row.get("geometri")
                    meta=row.get("metadata") or {}
                    ident=str(row["id"])
                    if not geom or not geom.get("wkt"):
                        inputs.append((ident,kind,None,{"nvdbType":typ,"version":meta.get("versjon"),"geometryMissing":True}))
                        continue
                    if str(geom.get("srid"))!="5973": raise ValueError("NVDB geometry CRS not confirmed")
                    inputs.append((ident,kind,transform(native_to_wgs,force_2d(from_wkt(geom["wkt"]))),{"nvdbType":typ,
                        "version":meta.get("versjon"),"startDate":meta.get("startdato"),
                        "geometryMetadata":{k:v for k,v in geom.items() if k not in ("wkt",)}}))
                page=j["metadata"]
                if page["returnert"]!=len(rows): raise ValueError("NVDB reported page count differs")
                if not rows: break
                # V4 supplies an opaque start token. Rebuild the next request using
                # the original bounded filter and trusted endpoint; do not follow
                # provider-generated links that may point at an alternate route.
                token=(page.get("neste") or {}).get("start")
                if token is not None and not isinstance(token,str):
                    raise ValueError("Unexpected NVDB pagination token")
                url=NVDB+str(typ)+"?"+urlencode([("kartutsnitt",",".join(map(str,native_bbox))),
                    ("srid",5973),("inkluder","geometri,metadata"),("antall",500),("start",token)]) if token else None
        source={"source":"Statens vegvesen, Nasjonal vegdatabank","licence":"NLOD 1.0",
                "licenceUrl":"https://data.norge.no/nlod/no/1.0","attribution":"Statens vegvesen, NVDB",
                "attributionUrl":"https://dataut.vegvesen.no/dataset/nasjonal-vegdatabank",
                "queries":queries,"nativeQueryBbox":list(native_bbox),"nativeSRID":5973,"objectTypes":{"60":"bridge","581":"tunnel"}}
    rows=[]; originals=[]; counts=collections.Counter(); missing=collections.Counter(); repaired=collections.Counter(); seen=set()
    for oid,kind,g,attrs in inputs:
        sourceid=f"{provider}:{kind}:{oid}"
        if sourceid in seen: raise ValueError("Repeated source ID")
        seen.add(sourceid)
        originals.append({"id":sourceid,"kind":kind,"attributes":attrs,"geometry":mapping(g) if g is not None else None})
        if g is None:
            missing[kind]+=1; continue
        projected=transform(TO_LAEA,g)
        if not projected.is_valid:
            repaired[kind]+=1
            projected=make_valid(projected)
        allowed={"Polygon"} if provider=="overture" else {"Polygon","LineString","Point"}
        for i,part in enumerate(sorted(parts(projected.intersection(extent),allowed),key=lambda p:p.wkb_hex)):
            if part.is_empty or not part.is_valid or not extent.buffer(1e-6).covers(part):
                raise ValueError("Invalid clipped source geometry")
            geo=transform(TO_WGS,part)
            if not geo.is_valid: raise ValueError("Invalid output geometry")
            rows.append({"type":"Feature","id":f"{sourceid}:{i}","properties":{"sourceId":sourceid,"kind":kind,**attrs},"geometry":mapping(geo)})
            counts[kind]+=1
    if not rows:
        page_counts = [q["objects"] for q in queries] if provider == "nvdb" else []
        raise ValueError(f"No geometry intersects pilot: {len(inputs)} returned, missing={dict(missing)}, pages={page_counts}")
    retained=out/"source-records.json.gz"
    write_gzip(retained,canonical(sorted(originals,key=lambda r:r["id"])))
    file=out/"features.geojson.gz"
    write_gzip(file,canonical({"type":"FeatureCollection","features":sorted(rows,key=lambda r:r["id"])}))
    source.update({"retrievedUTC":datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "snapshot":RELEASE if provider=="overture" else "live NVDB query at retrieval timestamp",
        "queryBboxWSEN":list(bbox),"boundsMapKm":REGIONS[pilot]["bounds"],"projection":CRS,
        "boundsProjectedM":list(extent.bounds),"retainedSource":metadata(retained),
        "coverage":"Bounded source observations; not a completeness guarantee."})
    if provider=="overture":
        tmp.unlink()
        tmp.with_suffix(tmp.suffix+".state").unlink(missing_ok=True)
    save_json(out/"source.json",source)
    check=json.loads(gzip.decompress(file.read_bytes()))["features"]
    if len(check)!=len({f["id"] for f in check}) or len(check)!=len(rows) or any(not shape(f["geometry"]).is_valid or not extent.buffer(0.01).covers(transform(TO_LAEA,shape(f["geometry"]))) for f in check):
        raise ValueError("Readback validation failed")
    save_json(report,{"features":len(rows),"classes":dict(counts),"missingGeometry":dict(missing),
        "repaired":dict(repaired),"sourceObjects":len(seen),"output":metadata(file),"source":metadata(out/"source.json"),
        "limitations":"No inferred heights, surveyed accuracy, or routing; NVDB geometry may be road-centreline-derived."})
    (out/"failure.json").unlink(missing_ok=True)
    print(provider,pilot,len(rows),dict(counts),dict(missing))

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("provider",choices=["overture","nvdb"])
    p.add_argument("pilot",choices=["aurland","oslo-lillestrom"])
    a=p.parse_args()
    try:
        stage(a.pilot,a.provider)
    except Exception as exc:
        if a.provider=="nvdb":
            save_json(OUT/"nvdb"/a.pilot/"failure.json",{"provider":"NVDB","pilot":a.pilot,"exception":type(exc).__name__,"detail":str(exc)[:1000],"utc":datetime.datetime.now(datetime.timezone.utc).isoformat()})
        raise
