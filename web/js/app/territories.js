// D10: source-backed sparse geometry in the existing Nordic LAEA world.
// No new grid, mainland IDs, inferred observations or competing renderer.
import { esc } from "../format.js";
import { showPanel } from "../ui/infoPanel.js";
import { installTerritoryDetail } from "./territory-detail.js";

const intersects=(b,v)=>b[0]<=v.x1&&b[2]>=v.x0&&b[1]<=v.y1&&b[3]>=v.y0;
const validBox=b=>Array.isArray(b)&&b.length===4&&b.every(Number.isFinite)&&b[0]<b[2]&&b[1]<b[3];
const displayName=e=>e.aliases?.length?e.name+" ("+e.aliases[0]+")":e.name;
const center=b=>[(b[0]+b[2])/2,(b[1]+b[3])/2];
function safeLink(url,label) {
  try {
    const u=new URL(url);
    if(u.protocol==="https:") return '<a href="'+esc(u.href)+'" target="_blank" rel="noopener noreferrer">'+esc(label)+'</a>';
  } catch {}
  return esc(label);
}

export function territoryIndex(manifest,world) {
  if(manifest?.schema_version!==1||!Array.isArray(manifest.coverage)||!Array.isArray(manifest.entities)||!Array.isArray(manifest.place_index)) return null;
  if(!["proj4","x0_km","y1_km"].every(k=>manifest.projection?.[k]===world.projection?.[k])) return null;
  const entities=new Map(manifest.entities.filter(e=>manifest.coverage.includes(e.id)).map(e=>[e.id,e]));
  if(!manifest.coverage.length||!manifest.coverage.every(id=>entities.has(id)&&/^territory:[A-Z-]+$/.test(id)&&validBox(manifest.bounds?.[id]))) return null;
  const boxes=manifest.coverage.map(id=>manifest.bounds[id]);
  const bounds={x0:Math.min(0,...boxes.map(b=>b[0]))-100,y0:Math.min(0,...boxes.map(b=>b[1]))-100,
    x1:Math.max(world.width,...boxes.map(b=>b[2]))+100,y1:Math.max(world.height,...boxes.map(b=>b[3]))+100};
  const search=[...entities.values()].map(e=>({entity:e.id,name:e.name,aliases:e.aliases,sub:"North Atlantic territory"}));
  for(const p of manifest.place_index) {
    if(entities.has(p.entity_id)&&Array.isArray(p.xy)&&p.xy.length===2&&p.xy.every(Number.isFinite))
      search.push({entity:p.entity_id,place:p.id,name:p.name,aliases:p.aliases,sub:displayName(entities.get(p.entity_id))});
  }
  return {manifest,entities,boxes:manifest.bounds,bounds,search};
}

function geometryPath(g) {
  const path=new Path2D();
  const polys=g.type==="Polygon"?[g.coordinates]:g.type==="MultiPolygon"?g.coordinates:[];
  for(const poly of polys) for(const ring of poly) {
    if(!ring.length) continue;
    path.moveTo(...ring[0]);
    for(let i=1;i<ring.length;i++) path.lineTo(...ring[i]);
    path.closePath();
  }
  return path;
}

export function installTerritories(app,index,{onSelect=()=>{}}={}) {
  const {manifest,entities,boxes}=index;
  // Four bounded packets; no dense ocean cells. Failed requests retry only on explicit selection.
  const packets=new Map(), pending=new Map(), failed=new Set();
  const hitCtx=document.createElement("canvas").getContext("2d");
  let selection=null,generation=0,revision=0,detailZoomBase=null;
  const detail=installTerritoryDetail(app,()=>{revision++;app.invalidate({passive:true});},manifest.projection);

  function load(id,{retry=false}={}) {
    if(!entities.has(id)) return Promise.resolve(null);
    if(packets.has(id)) return Promise.resolve(packets.get(id));
    if(pending.has(id)) return pending.get(id);
    if(failed.has(id)&&!retry) return Promise.resolve(null);
    failed.delete(id);
    const task=fetch("data/territories/"+id.split(":")[1]+".json").then(async response=>{
      if(!response.ok) throw Error("HTTP "+response.status);
      const p=await response.json();
      if(p.schema_version!==1||p.entity_id!==id||p.land?.length!==1||p.land[0].entity_id!==id||!validBox(p.land[0].bbox)||
         p.land[0].bbox.some((v,i)=>v!==boxes[id][i])||!Array.isArray(p.places)||!Array.isArray(p.environment)||!Array.isArray(p.population))
        throw Error("Invalid territory packet");
      const part={data:p,land:geometryPath(p.land[0].geometry),environment:p.environment.map(r=>({layer:r.layer,path:geometryPath(r.geometry)}))};
      packets.set(id,part);
      revision++;
      app.invalidate({passive:true});
      app.minimap.rebuild();
      return part;
    }).catch(()=>{failed.add(id);return null;}).finally(()=>pending.delete(id));
    pending.set(id,task);
    return task;
  }

  function loadVisible() {
    const v=app.cam.view();
    for(const id of entities.keys()) if(intersects(boxes[id],v)) void load(id);
  }

  function clear() {
    if(detailZoomBase!==null){app.cam.maxScale=detailZoomBase;detailZoomBase=null;app.cam.scale=app.cam.clampScale(app.cam.scale);}
    generation++;
    selection=null;
    app.state.selectedTerritory=null;
  }

  async function select(id,placeId=null,{fly=true}={}) {
    if(!entities.has(id)) return false;
    const token=++generation;
    const part=await load(id,{retry:true});
    if(token!==generation) return false;
    if(!part) {
      app.ui.toast("Territory data could not be loaded. Search again to retry.");
      app.hash.update();
      return false;
    }
    await detail.ready;
    if(token!==generation)return false;
    app.clearSelection();
    const entity=entities.get(id),p=part.data,place=p.places.find(r=>r.id===placeId)||null;
    const pilot=detail.pilot(id,place);
    const officialFaroe=pilot?.id==="torshavn"&&!!detail.byId("torshavn-official-candidate");
    selection={id,placeId:place?.id||null};
    const name=displayName(entity);
    const population=p.population.filter(r=>r.geography==="territory_total").sort((a,b)=>b.reference_date.localeCompare(a.reference_date))[0];
    const source=population&&manifest.population_sources.find(r=>r.id===population.source_id);
    const populationRows=p.population.slice().sort((a,b)=>b.reference_date.localeCompare(a.reference_date)||a.geography.localeCompare(b.geography))
      .map(r=>"<tr><td>"+esc(r.reporting_area_name||"Territory total")+"</td><td>"+esc(r.reference_date)+"</td><td>"+r.value.toLocaleString("en-GB")+"</td></tr>").join("");
    const affiliation=entity.affiliation==="DK"?"Self-governing territory within the Kingdom of Denmark.":"Norwegian territory.";
    app.state.selectedTerritory={id,name,placeId:place?.id||null,placeName:place?.name||null};
    showPanel({kind:"territory",id:place?.id||id,stripe:"#547d88",title:place?.name||name,sub:esc(place?name:affiliation),
      sections:[
        {title:"Geography",html:"<p>"+esc(affiliation)+" "+safeLink(entity.legal_source,"Legal status")+"</p><p>"+(place?esc(place.lat.toFixed(4)+"°, "+place.lon.toFixed(4)+"° (approximate place coordinates from Natural Earth)"):(p.land[0].source_publisher==="Norsk Polarinstitutt"?"Jan Mayen coastline from the Norwegian Polar Institute’s J50 map data (1:50,000).":"Generalized Natural Earth coastlines and mapped glaciated areas."))+"</p>"},
        {title:"Population",html:population?"<p><strong>"+population.value.toLocaleString("en-GB")+"</strong> people · "+esc(population.reference_date)+"</p><p>"+safeLink(source?.url,source?.publisher||"Population source")+"</p><p>Reporting scope: "+esc(entity.statistical_domain||"Separate territory")+". Not included in mainland totals.</p>":"<p>No published population figure in this dataset.</p>"},
        populationRows?{title:"Published figures",html:'<details><summary>Show population observations</summary><table><thead><tr><th scope="col">Area</th><th scope="col">Date</th><th scope="col">People</th></tr></thead><tbody>'+populationRows+'</tbody></table></details>'}:null,
        {title:"Named locations",html:p.places.length?p.places.map(r=>'<button type="button" class="link" data-territory-place="'+esc(r.id)+'">'+esc(r.name)+'</button>').join(" · "):"<p>No named locations in this source subset.</p>"},
        {title:"Coverage",html:"<p>The overview shows shaded relief. Local detail covers selected areas. Mainland statistics and simulation cover Norway, Sweden and Denmark separately from these territories.</p>"+(pilot?.id==="nuuk"?"<p>At 2 km, shading shows the shape of the land. Roads, buildings and water come from OpenStreetMap.</p>":pilot?.id==="torshavn"?("<p>The close view shows selected ponds and streams west of the town centre.</p>"+(officialFaroe?"<p>Selected existing buildings and surface roads from the Faroese Environment Agency, Umhvørvisstovan. Coverage is limited; crossings and routing are not included.</p>":"")):pilot?.id==="longyearbyen"?"<p>The close view shows selected buildings and roads, coast and water from OpenStreetMap. It is not a complete settlement inventory.</p>":"")+(pilot?'<button type="button" class="link" data-territory-detail="true">Explore detailed 2 km view</button>':"") }],
      foot:(p.land[0].source_publisher==="Norsk Polarinstitutt"?safeLink(p.land[0].source_url,"Norwegian Polar Institute · CC BY 4.0")+" · <a href='data/territories/J50-license.txt' target='_blank' rel='noopener noreferrer'>Source license</a> · ":"")+safeLink("https://www.naturalearthdata.com/about/terms-of-use/","Natural Earth · public domain")+" · "+safeLink("https://www.openstreetmap.org/copyright","© OpenStreetMap contributors")+' · <a href="data/territory-detail/sources.html" target="_blank" rel="noopener noreferrer">'+(officialFaroe?"Detail sources and reuse":"OSM detail data (ODbL)")+"</a> · "+safeLink("https://www.ncei.noaa.gov/products/etopo-global-relief-model","NOAA ETOPO")+" · "+safeLink("https://cds.climate.copernicus.eu/datasets/satellite-land-cover","ESA CCI/C3S land cover")+" · "+safeLink("https://esa-worldcover.org/en/data-access","ESA WorldCover")+" · "+safeLink("https://copernicus-dem-30m.s3.amazonaws.com/readme.html","Copernicus DEM"),
      onClose:()=>app.clearSelection(),
      wire(panel){panel.querySelectorAll("[data-territory-place]").forEach(b=>b.onclick=()=>select(id,b.dataset.territoryPlace));
        const button=panel.querySelector("[data-territory-detail]");if(button&&pilot)button.onclick=()=>openDetail(pilot);}

    });
    if(fly) {
      if(place) app.flyTo(...place.xy,Math.min(app.cam.maxScale,Math.max(1.5,app.cam.scale)));
      else app.fitBounds(...boxes[id],{maxScale:Math.min(app.cam.maxScale,5)});
    }
    onSelect();
    app.requestDraw();
    app.hash.update();
    return true;
  }

  function openDetail(pilot) {
    if(!pilot)return false;
    if(detailZoomBase===null)detailZoomBase=app.cam.maxScale;
    app.cam.maxScale=Math.max(detailZoomBase,app.cam.w/2);
    app.flyTo(...(pilot.focus?.xy||center(pilot.bounds)),app.cam.w/2);
    return true;
  }

  function hit(x,y,Rpx) {
    const tolerance=7*app.w.grid.R/Math.max(Rpx,0.001);
    for(const [id,part] of packets) {
      if(app.cam.scale>=0.35&&app.cam.w/app.cam.scale>12) for(const p of part.data.places)
        if(Math.hypot(x-p.xy[0],y-p.xy[1])<=tolerance) return {id,place:p};
      const localHit=detail.coastalHit(id,x,y,hitCtx);
      if(localHit===true)return {id,place:null};
      if(localHit===false)continue;
      if(x>=boxes[id][0]&&x<=boxes[id][2]&&y>=boxes[id][1]&&y<=boxes[id][3]&&hitCtx.isPointInPath(part.land,x,y,"evenodd"))
        return {id,place:null};
    }
    return null;
  }

  app.registerStaticLayer({id:"north-atlantic-territories",z:72,sig:()=>String(revision),
    draw(ctx,vp,w,o) {
      detail.beginFrame();
      loadVisible();
      for(const [id,part] of packets) {
        if(!intersects(boxes[id],vp)) continue;
        ctx.fillStyle=app.state.lens?"#55534d":"#789078";
        ctx.fill(part.land,"evenodd");
        if(!app.state.lens) {
          detail.drawOverview(ctx,vp,id,part.land);
          ctx.fillStyle="#d8e1e5";
          for(const e of part.environment) if(e.layer==="ice") ctx.fill(e.path,"evenodd");
        }
        ctx.strokeStyle="#374b54";
        ctx.lineWidth=0.9/vp.s;
        ctx.stroke(part.land);
        if(!app.state.lens)detail.drawLocal(ctx,vp,id,o);
        o.screen();
        const [sx,sy]=o.toScreen(...center(boxes[id]));
        ctx.font="600 12px sans-serif";ctx.textAlign="center";ctx.textBaseline="bottom";
        ctx.strokeStyle="#203542";ctx.lineWidth=3;ctx.fillStyle="#f5f2e8";
        const label=displayName(entities.get(id));
        ctx.strokeText(label,sx,sy);ctx.fillText(label,sx,sy);
        if(vp.s>=0.35&&(vp.widthKm??vp.cssW/vp.s)>12) for(const p of part.data.places) {
          const [px,py]=o.toScreen(...p.xy);
          if(px<-50||py<-30||px>vp.cssW+50||py>vp.cssH+30) continue;
          ctx.beginPath();ctx.arc(px,py,3.5,0,Math.PI*2);ctx.fillStyle="#f4d79a";ctx.fill();
          ctx.strokeStyle="#203542";ctx.lineWidth=1;ctx.stroke();
          ctx.font="11px sans-serif";ctx.textAlign="left";ctx.textBaseline="middle";
          ctx.strokeStyle="#203542";ctx.lineWidth=3;ctx.fillStyle="#f5f2e8";
          ctx.strokeText(p.name,px+6,py);ctx.fillText(p.name,px+6,py);
        }
        o.world();
      }
    },
    hit,tooltip:item=>esc(item.place?.name||displayName(entities.get(item.id))),
    click:item=>{void select(item.id,item.place?.id,{fly:false});return true;}
  });
  app.on("camera",loadVisible);
  app.hash.register("territory",{
    get:()=>selection?[selection.id,selection.placeId].filter(Boolean).join("|"):null,
    set:value=>{
      if(!value){if(selection) app.clearSelection();else generation++;return;}
      const [id,place]=value.split("|");
      void select(id,place,{fly:!new URLSearchParams(location.hash.slice(1)).has("at")});
    }
  });
  return {select,clear,openDetail:id=>openDetail(detail.byId(id)),detailStats:()=>detail.stats(),loaded:()=>[...packets.keys()],failed:()=>[...failed],bounds:index.bounds,
    drawOverview(ctx){for(const part of packets.values()){ctx.fillStyle="#789078";ctx.fill(part.land,"evenodd");}}
  };
}
