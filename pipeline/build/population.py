"""Explicit fixed-frame census population rebuild. Does not rebuild geography.

Input: verified official census interim, cached municipality polygons and
accessibility observations. Output: world population, city anchors/derived
distance, affected lenses and source entry. The CLI's transactional guard
validates the complete candidate. Publication rights are a separate gate.
"""
from collections import Counter, defaultdict
import csv
import numpy as np
import shapely
from shapely.ops import transform
from shapely.strtree import STRtree
from pyproj import Transformer
from scipy.spatial import cKDTree
from ..core import geo, fetch
from ..core.paths import RAW, INTERIM, WEB_DATA
from ..core.store import read_json, write_json
from ..core.population_spatial import validate_population_spatial
from ..sources.census_population import CensusPopulation2021, SOURCE_ID, ARCHIVE, ARCHIVE_SHA, file_digest
from . import admin, catalog

COUNTRIES=("NO","SE","DK")
def verified_file(source, name):
    ok, why=fetch.verify(source,name)
    if not ok: raise ValueError(f"{source}/{name}: {why}")
    return RAW/source/name

def allocate(world, cities, polygons, cells):
    ids=[m["geoid"] for m in world["counties"]]
    by_id={c["id"]:c for c in cities}
    if len(ids)!=len(set(ids)) or set(ids)!=set(by_id) or not set(ids)<=set(polygons):
        raise ValueError("municipality universe mismatch")
    country=np.array([COUNTRIES.index(mid[:2]) for mid in ids])
    project=Transformer.from_crs(4326,3035,always_xy=True).transform
    geoms=[transform(project,polygons[mid]).buffer(0) for mid in ids]
    if any(g.is_empty or not g.is_valid for g in geoms):raise ValueError("invalid polygon")
    x,y,v,tags=(cells[k] for k in ("X","Y","population_raw","reporting_countries"))
    # Preserve ambiguity even when a reporting country is outside Scandinavia.
    mask=np.zeros(len(v),dtype=np.uint8)
    shared=np.zeros(len(v),dtype=bool)
    for k,t in enumerate(tags):
        cc=set(str(t).split(","))-{""}
        mask[k]=sum(1<<j for j,c in enumerate(COUNTRIES) if c in cc)
        shared[k]=len(cc)>1
    keep=(v>0)&(mask>0)
    x,y,v,mask,shared=x[keep]+500,y[keep]+500,v[keep],mask[keep],shared[keep]
    pts=shapely.points(x,y); tree=STRtree(geoms)
    pi,gi=tree.query(pts,predicate="within")
    ok=(mask[pi]&(1<<country[gi]))!=0
    pi,gi=pi[ok],gi[ok]
    count=np.bincount(pi,minlength=len(x))
    assigned=np.full(len(x),-1,dtype=int)
    one=count[pi]==1;assigned[pi[one]]=gi[one]
    ambiguous=(count>1)|shared
    assigned[ambiguous]=-1
    for j in range(3):
        members=np.where(country==j)[0]
        miss=np.where((assigned<0)&~ambiguous&(mask==(1<<j)))[0]
        if not len(miss) or not len(members):continue
        pair,dist=STRtree([geoms[i] for i in members]).query_nearest(pts[miss],max_distance=1500,all_matches=True,return_distance=True)
        unique=np.bincount(pair[0],minlength=len(miss))[pair[0]]==1
        assigned[miss[pair[0][unique]]]=members[pair[1][unique]]
    g=world["grid"];frame=geo.Frame(world["projection"]["x0_km"],world["projection"]["y1_km"])
    if world["projection"]["proj4"]!=geo.NORDIC_LAEA:raise ValueError("unexpected projection")
    mx,my=frame.from_3035(x,y)
    h=geo.cell_at(mx,my,g["radius"],g["cols"],g["rows"])
    own=np.array(world["owner"]); county=np.array(world["county"]);n=len(own)
    eligible=np.zeros(len(h),dtype=bool)
    idx=np.where((assigned>=0)&(h>=0))[0];idx=idx[own[h[idx]]>=0]
    if np.any(county[h[idx]]<0):raise ValueError("owned hex missing municipality")
    eligible[idx]=country[county[h[idx]]]==country[assigned[idx]]
    arrays={str(y):np.zeros(n,dtype=np.int64) for y in (2016,2026)}
    ledger=[];remainder=[];peaks={}
    for i,mid in enumerate(ids):
        sel=np.where(assigned==i)[0]; weights=Counter()
        for hh,w in zip(h[sel],v[sel]):weights[int(hh)]+=int(w)
        if len(sel):
            # Source order breaks ties deterministically, matching pinned intake.
            k=sel[np.argmax(v[sel])]
            peaks[mid]=(float(mx[k]),float(my[k]),int(h[k]))
        unknown=not weights
        if unknown:weights={-1:1}
        hh=np.array(sorted(weights));ww=[weights[j] for j in hh];den=sum(ww)
        valid=[0<=j<n and own[j]>=0 and country[county[j]]==country[i] for j in hh]
        entry={"id":mid,"years":{}}
        for yr,arr in arrays.items():
            total=by_id[mid]["population"] if yr=="2026" else by_id[mid]["pop_series"].get(yr)
            if total is None:entry["years"][yr]=None;continue
            # Exact integer largest-remainder rounding; no floating tie ambiguity.
            portions=[divmod(int(total)*w,den) for w in ww]
            whole=[q for q,_ in portions]
            for k in sorted(range(len(hh)),key=lambda k:(-portions[k][1],int(hh[k])))[:int(total)-sum(whole)]:whole[k]+=1
            base=rem=0
            for j,w,p,ok in zip(hh,ww,whole,valid):
                if ok:arr[j]+=p;base+=p
                else:
                    reason="no_spatial_weights" if unknown else "outside_frame" if j<0 else "unowned_hex" if own[j]<0 else "different_dominant_country"
                    remainder.append({"id":mid,"year":int(yr),"hex":int(j) if j>=0 else None,"weight":None if unknown else w,"population":p,"reason":reason});rem+=p
            entry["years"][yr]={"published":int(total),"allocated_on_owned_hexes":base,"spatial_remainder":rem}
        ledger.append(entry)
    spatial={"schema":1,"weight_year":2021,"source":SOURCE_ID,"method":"Original containing hex; same-country bounded unique municipal fallback; ambiguous reporting countries excluded; exact integer largest remainder","records":remainder,"municipal_allocations":ledger,"historical_missing_municipalities":sum(r["years"]["2016"] is None for r in ledger)}
    return arrays,spatial,peaks,(x[eligible],y[eligible],v[eligible],h[eligible]),{"assigned_weight":int(v[assigned>=0].sum()),"unassigned_weight":int(v[assigned<0].sum()),"ambiguous_weight":int(v[ambiguous].sum())}

def reconcile_anchors(world,cities,peaks):
    """Keep selection cell, footprint and stable identifiers. Move only inside the existing selected hex."""
    frame=geo.Frame(world["projection"]["x0_km"],world["projection"]["y1_km"])
    g=world["grid"];review=[]
    for c in cities:
        if c["anchor"]!="grid-peak":continue
        peak=peaks.get(c["id"])
        if peak is None:
            review.append({"id":c["id"],"status":"no_observed_peak"});continue
        x,y,h=peak;rx,ry=round(x,1),round(y,1)
        lon,lat=frame.to_ll(rx,ry)
        same=int(geo.cell_at([rx],[ry],g["radius"],g["cols"],g["rows"])[0])==c["cell"]==h
        if same:
            c.update(x=rx,y=ry,lon=round(float(lon),4),lat=round(float(lat),4))
        c["population_grid_anchor_candidate"]={"x":round(x,3),"y":round(y,3),"source_hex":h,"status":"active_same_selection_hex" if same else "retained_selection_anchor"}
        review.append({"id":c["id"],"status":c["population_grid_anchor_candidate"]["status"]})
    # Recompute distance from actual active positions; preserve banner ordering and prominence
    # as selection/render identity (not a fresh hierarchy classification).
    xy=np.array([[c["x"],c["y"]] for c in cities]);p=np.array([c["population"] for c in cities])
    for i,c in enumerate(cities):
        bigger=p>p[i]
        c["nearest_bigger_km"]=round(float(np.linalg.norm(xy[bigger]-xy[i],axis=1).min()),1) if bigger.any() else None
    return review

def metric_input_paths(weights):
    x,y,_,_=weights
    tiles=set(zip((x//1000//128).tolist(),(y//1000//128).tolist()))
    return {f"{ds}/1000m/{tx}/{ty}.csv" for ds in ("accessibility","road_transp_perf") for tx,ty in tiles}


def metric_values(world,weights):
    x,y,v,h=weights;n=len(world["owner"])
    tiles=defaultdict(dict)
    for i,(xx,yy) in enumerate(zip(x//1000,y//1000)):
        tiles[int(xx//128),int(yy//128)][int(xx%128),int(yy%128)]=i
    datasets={"accessibility":{"hospital":"avg_time_nearest_h","school":"avg_time_nearest_ep"},"road_transp_perf":{"road_reach":"ra"}}
    sums={k:np.zeros(n) for ds in datasets.values() for k in ds};den={k:np.zeros(n) for k in sums}
    for ds,cols in datasets.items():
        for (tx,ty),keys in sorted(tiles.items()):
            path=verified_file("gisco_grids",f"{ds}/1000m/{tx}/{ty}.csv")
            with path.open(encoding="utf-8-sig",newline="") as stream:
                rows=csv.DictReader(stream)
                if not {"x","y",*cols.values()}<=set(rows.fieldnames or []):raise ValueError("metric schema mismatch")
                seen=set()
                for row in rows:
                    key=int(row["x"]),int(row["y"])
                    if key not in keys:continue
                    if key in seen:raise ValueError("duplicate accessibility cell")
                    seen.add(key);i=keys[key]
                    for k,col in cols.items():
                        try:val=float(row[col])
                        except (ValueError,TypeError):continue
                        if np.isfinite(val) and val>=0:
                            sums[k][h[i]]+=val*v[i];den[k][h[i]]+=v[i]
    owned=np.where(np.array(world["owner"])>=0)[0]
    return {k:[round(float(sums[k][i]/den[k][i]),1) if den[k][i]>0 else None for i in owned] for k in sums}

def build():
    world,cities,lenses,sources=(read_json(WEB_DATA/f"{k}.json") for k in ("world","cities","lenses","sources"))
    receipt=read_json(INTERIM/f"{SOURCE_ID}.json");p=INTERIM/f"{SOURCE_ID}.npz"
    manifest=fetch.read_manifest(SOURCE_ID)["files"].get(ARCHIVE,{})
    if receipt.get("archive_sha256")!=ARCHIVE_SHA or manifest.get("sha256")!=ARCHIVE_SHA or file_digest(p)!=receipt.get("processed_sha256"):
        raise ValueError("census source receipt mismatch")
    for name in ("no_kommuner_2024.geojson","se_kommuner.geojson","dk_kommuner.geojson"):verified_file("boundaries",name)
    with np.load(p,allow_pickle=False) as cells:
        arrays,spatial,peaks,weights,stats=allocate(world,cities,admin.polygons(),cells)
    world.update(pop=arrays["2026"].tolist(),pop_2016=arrays["2016"].tolist(),population_spatial=spatial)
    world["tables"]["notes"]["population"]="2021 official census weights allocated to municipal totals, with separate coastal/boundary remainder; no relocation."
    anchor_review=reconcile_anchors(world,cities,peaks)
    metrics=metric_values(world,weights)
    g=world["grid"];owned=np.where(np.array(world["owner"])>=0)[0]
    area=3*np.sqrt(3)/2*g["radius"]**2
    metrics["density"]=[round(world["pop"][i]/area,2) for i in owned]
    cx,cy=geo.centers(g["radius"],g["cols"],g["rows"])
    towns=[[c["x"],c["y"]] for c in cities if c["population"]>=50000]
    d,_=cKDTree(towns).query(np.c_[cx,cy])
    metrics["remoteness"]=[round(float(d[i]),1) for i in owned]
    if lenses.get("packed")!="owned":raise ValueError("unsupported lens packing")
    for l in lenses["lenses"]:
        k=l["id"]
        if k not in metrics:continue
        l["values"]=metrics[k]
        if k=="density":
            l.update(source="ssb, scb, dst, "+SOURCE_ID,description="Residents per km² of owned hex area, using 2021 census weights and 2026 municipal totals.",note="Coastal and boundary remainder shown separately; not part of the colour scale.")
        elif k!="remoteness":
            l.update(source="gisco_grids, "+SOURCE_ID,note="Existing observation weighted by assigned 2021 census population in owned hexes; no observation where weights are absent.")
    # Preserve the precise input identities, even when the general catalogue contains
    # other versions of these mixed-source tiles or abbreviates its file list.
    metric_paths=metric_input_paths(weights)
    spatial["provenance"]={"census_archive_sha256":ARCHIVE_SHA,
        "census_interim_sha256":receipt["processed_sha256"],
        "boundary_inputs":[{"path":name,**{k:entry[k] for k in ("url","sha256","bytes")}}
          for name,entry in sorted(fetch.read_manifest("boundaries")["files"].items())
          if name in ("no_kommuner_2024.geojson","se_kommuner.geojson","dk_kommuner.geojson")],
        "accessibility_inputs":[{"path":name,**{k:entry[k] for k in ("url","sha256","bytes")}}
          for name,entry in sorted(fetch.read_manifest("gisco_grids")["files"].items())
          if name in metric_paths],
        "note":"Input identities, not clearance of dataset-specific publication rights."}
    record=catalog.source_record(CensusPopulation2021())
    sources=[s for s in sources if s["id"]!=SOURCE_ID]+[record]
    errors=validate_population_spatial(world,cities,sources)
    if errors:raise ValueError("; ".join(errors))
    for name,value in (("world",world),("cities",cities),("lenses",lenses),("sources",sources)):write_json(WEB_DATA/f"{name}.json",value)
    write_json(INTERIM/"_census_build_review.json",stats|{"anchor_review":anchor_review,"spatial_remainder":sum(r["population"] for r in spatial["records"] if r["year"]==2026)})
    print("    census fixed-frame build complete; publication rights and release gates apply")
