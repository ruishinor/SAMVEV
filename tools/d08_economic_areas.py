"""D08: reuse verified W02 and R02 mapped economic areas; no acquisition."""
from collections import Counter
from pathlib import Path
import argparse
import json

from shapely import make_valid
from shapely.geometry import shape
from shapely.ops import transform
from w06_landscape_tiles import (ROOT, REGIONS, CRS, D04, W02, PILOTS, SPAN_KM,
    FORWARD, load, require, verified, compile_pilot, save_json, digest)

OUT = ROOT / "data/prepared/d08/economic-areas"
N50_CLASSES = {"Industriområde":"industrial-area", "Steinbrudd":"quarry-area",
               "Lufthavn":"airport-area", "Rullebane":"runway-area"}
OSM_CLASSES = {"industrial-area":"industrial-area", "commercial-area":"commercial-area"}
EXPECTED = {"oslo-lillestrom":{"Industriområde":66,"Steinbrudd":12,"Lufthavn":3,"Rullebane":1},
            "aurland":{"Steinbrudd":2},
            "herning":{"industrial-area":27,"commercial-area":7},
            "bergen":{"Industriområde":27,"Steinbrudd":3},
            "eidfjord":{"Industriområde":1,"Steinbrudd":2},
            "alesund":{"Industriområde":1,"Steinbrudd":1}}
R02_REVISION = "815bf887fa1a6b68b3d563024f74b5f804a8e491"

def source_rows(pilot, osm_dir, n50_dir=W02):
    if pilot == "herning":
        path = osm_dir / "features.geojson.gz"
        manifest = load(osm_dir / "source.json")
        validation = load(osm_dir / "validation.json")
        require(manifest["source"]=="OpenStreetMap contributors" and manifest["licence"]=="ODbL 1.0",
                "OSM source identity")
        require(digest(osm_dir/"source.json")==validation["source"]["sha256"],"OSM manifest hash")
        doc=verified(path,validation["output"])
        require(Counter(f["properties"]["kind"] for f in doc["features"])==validation["classes"],"OSM classes")
        rows=[]
        for f in doc["features"]:
            p=f["properties"]; cls=p["kind"]
            if cls not in OSM_CLASSES: continue
            g=shape(f["geometry"])
            require(g.is_valid and g.geom_type=="Polygon","OSM source geometry")
            rows.append((f["id"],OSM_CLASSES[cls],cls,make_valid(transform(FORWARD,g)),
                         {k:p[k] for k in ("sourceId","landuse") if k in p}))
        source={"publisher":manifest["source"],"licence":manifest["licence"],"licenceUrl":manifest["licenceUrl"],
                "attribution":manifest["attribution"],"snapshot":manifest["snapshot"],
                "sourceRevision":R02_REVISION,"inputSha256":validation["output"]["sha256"],
                "sourceDatabase":"data/prepared/r02/osm/herning"}
    else:
        m=load(n50_dir/pilot/"coverage.json"); src=load(n50_dir/"sources.json")
        spec=next(s for s in m["outputs"] if s["file"]=="land-cover-polygon.geojson.gz")
        require(spec in src["outputs"][pilot] and m["projection"]==CRS and m["boundsMapKm"]==REGIONS[pilot]["bounds"],"N50 manifest")
        doc=verified(n50_dir/pilot/spec["file"],spec)
        require(Counter(f["properties"]["sourceClass"] for f in doc["features"])==spec["classes"],"N50 classes")
        rows=[]
        for f in doc["features"]:
            p=f["properties"]; cls=p["sourceClass"]
            if cls not in N50_CLASSES: continue
            g=shape(f["geometry"])
            require(g.is_valid and g.geom_type=="Polygon","N50 source geometry")
            attrs={k:p["sourceProperties"][k] for k in ("navn","iatakode","icaokode","datafangstdato","oppdateringsdato")
                   if p["sourceProperties"].get(k) is not None}
            rows.append((f["id"],N50_CLASSES[cls],cls,make_valid(transform(FORWARD,g)),attrs))
        source={"publisher":src["source"],"licence":src["licence"],"licenceUrl":src["licenceUrl"],
                "attribution":"Kartverket N50 Kartdata, CC BY 4.0; clipped and projected.",
                "sourceReference":src["sourceReference"],"inputSha256":spec["sha256"],
                "sourceDatabase":f"data/prepared/{pilot}/source-manifest.json" if pilot in ("bergen", "eidfjord", "alesund") else "data/prepared/w02/n50/"+pilot}
    require(Counter(r[2] for r in rows)==EXPECTED[pilot],"Economic source counts changed")
    return rows,source

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--osm-dir",type=Path,default=ROOT/"data/prepared/r02/osm/herning")
    parser.add_argument("--pilot",choices=EXPECTED)
    parser.add_argument("--n50-dir",type=Path,default=W02)
    parser.add_argument("--water-dir",type=Path,default=D04)
    parser.add_argument("--output",type=Path)
    args=parser.parse_args()
    if (args.pilot or args.n50_dir != W02 or args.water_dir != D04) and args.output is None:
        parser.error("A different pilot or source requires --output")
    terrain=load(ROOT/"web/terrain/index.json")
    output=args.output or OUT
    pilots=(args.pilot,) if args.pilot else PILOTS
    reports=[]; tiles=[]
    for pilot in pilots:
        report, records=compile_pilot(pilot,load_rows=lambda p:source_rows(p,args.osm_dir,args.n50_dir),
                                      output=output,water_dir=args.water_dir)
        reports.append(report);tiles.extend(records)
    require(len({t["key"] for t in tiles})==len(tiles) and (args.pilot or len(tiles)==80),"Tile grid")
    save_json(output/"index.json",dict(version=1,projection=terrain["projection"],tileSpanKm=SPAN_KM,
        source="W02 N50 and R02 OSM economic area boundaries",regions=reports,tiles=tiles,
        representation="Mapped source boundaries only; no facility identity linkage, ownership or economic statistics."))
    print(json.dumps({"regions":reports,"tiles":len(tiles),"bytes":sum(t["bytes"] for t in tiles)},ensure_ascii=False))
if __name__=="__main__":
    main()
