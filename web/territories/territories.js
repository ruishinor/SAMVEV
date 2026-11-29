const $=id=>document.getElementById(id), map=$("territory-map"), ns="http://www.w3.org/2000/svg";
let manifest,data,entity,selected=null,home,view,drag=null,markers=[],pending=null,sequence=0,retry=null;
const number=new Intl.NumberFormat("en-GB");
function node(tag,content){const e=document.createElement(tag);if(content!=null)e.textContent=content;return e}
function svg(tag,attrs){const e=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));return e}
function link(label,url){const a=node("a",label);try{const u=new URL(url);if(u.protocol==="https:"){a.href=u.href;a.target="_blank";a.rel="noopener noreferrer"}}catch{}return a}
function pathOf(g){const polys=g.type==="Polygon"?[g.coordinates]:g.coordinates;return polys.map(poly=>poly.map(r=>r.map(([x,y],i)=>(i?"L":"M")+x+" "+y).join(" ")+"Z").join(" ")).join(" ")}
function boxFor(b){const w=b[2]-b[0],h=b[3]-b[1],pad=Math.max(w,h)*.08;return [b[0]-pad,b[1]-pad,w+2*pad,h+2*pad]}
function update(){
 map.setAttribute("viewBox",view.join(" "));
 const r=map.getBoundingClientRect(),units=Math.max(view[2]/Math.max(r.width,1),view[3]/Math.max(r.height,1));
 for(const m of markers){m.dot.setAttribute("r",5*units);m.label.setAttribute("x",m.place.xy[0]+9*units);m.label.setAttribute("y",m.place.xy[1]-7*units);m.label.setAttribute("font-size",12*units)}
 $("scale").textContent="View width ≈ "+number.format(Math.round(view[2]))+" km";
 $("zoom-in").disabled=view[2]<=home[2]/32+.001;$("zoom-out").disabled=view[2]>=home[2]*1.5-.001;
}
function clampView(){const [x,y,w,h]=home;view[0]=Math.max(x-view[2]*.85,Math.min(x+w-view[2]*.15,view[0]));view[1]=Math.max(y-view[3]*.85,Math.min(y+h-view[3]*.15,view[1]))}
function fit(){view=[...home];update()}
function zoom(f){const cx=view[0]+view[2]/2,cy=view[1]+view[3]/2,w=Math.max(home[2]/32,Math.min(home[2]*1.5,view[2]*f)),h=w*home[3]/home[2];view=[cx-w/2,cy-h/2,w,h];clampView();update()}
function pan(dx,dy){view[0]+=dx;view[1]+=dy;clampView();update()}
function write(){const u=new URL(location.href);u.searchParams.set("entity",entity.id);if(selected)u.searchParams.set("place",selected.id);else u.searchParams.delete("place");if(u.href!==location.href)history.pushState(null,"",u)}
function showPlace(place,move=false,writeURL=true){
 selected=place||null;
 for(const m of markers){m.dot.classList.toggle("selected",m.place===selected);m.label.hidden=m.place!==selected;m.label.setAttribute("visibility",m.place===selected?"visible":"hidden")}
 for(const b of $("places").querySelectorAll("button"))b.setAttribute("aria-pressed",String(b.dataset.id===selected?.id));
 $("place-detail").textContent=selected?selected.name+" · "+selected.lat.toFixed(4)+"°, "+selected.lon.toFixed(4)+"° (source coordinates)":"Select a named location to centre the map.";
 if(move&&selected){const w=Math.max(home[2]/12,Math.min(view[2],home[2]/4)),h=w*home[3]/home[2];view=[selected.xy[0]-w/2,selected.xy[1]-h/2,w,h];clampView();update()}
 if(writeURL)write();
}
function renderPlaces(){
 const filter=$("place-search").value.toLowerCase().trim(),list=$("places");list.replaceChildren();
 const rows=data.places.filter(p=>p.entity_id===entity.id&&[p.name,...p.aliases||[]].join(" ").toLowerCase().includes(filter));
 for(const p of rows){const b=node("button",p.name);b.type="button";b.dataset.id=p.id;b.setAttribute("aria-pressed",String(p===selected));b.onclick=()=>showPlace(p,true);list.append(b)}
 if(!rows.length)list.append(node("p",filter?"No matching named locations.":"No named locations in this source subset."));
}
function showPopulation(){
 const rows=data.population.filter(r=>r.entity_id===entity.id).sort((a,b)=>b.reference_date.localeCompare(a.reference_date)||a.geography.localeCompare(b.geography));
 const latest=rows.find(r=>r.geography==="territory_total"),p=$("population"),s=$("population-source"),body=$("population-rows");
 p.textContent=latest?number.format(latest.value)+" people":"No published population figure in this dataset.";
 s.replaceChildren();body.replaceChildren();
 if(latest){const source=data.population_sources.find(x=>x.id===latest.source_id);s.append(node("span","Reference date: "+latest.reference_date+" · "),link(source.publisher+" — "+source.title,source.url));}
 $("population-detail").hidden=!rows.length;
 $("reporting-scope").textContent=entity.statistical_domain?"Reporting scope: "+entity.statistical_domain+". Not part of mainland totals.":"No separate statistical reporting domain in this dataset.";
 for(const r of rows){const tr=node("tr"),source=data.population_sources.find(x=>x.id===r.source_id),cell=node("td");cell.append(link(r.reporting_area_name||"Territory total",source.url));tr.append(cell,node("td",r.reference_date),node("td",number.format(r.value)));body.append(tr)}
}
async function choose(id,placeId=null,writeURL=true){
 id=manifest.coverage.includes(id)?id:manifest.coverage[0];
 const token=++sequence;
 pending?.abort();pending=new AbortController();
 $("retry").hidden=true;
 $("status").textContent="Loading "+manifest.entities.find(e=>e.id===id).name+"…";
 try{
  if(entity?.id!==id){
   const response=await fetch("../data/territories/"+id.split(":")[1]+".json",{signal:pending.signal});
   if(!response.ok)throw Error("Map data unavailable");
   const part=await response.json();
   if(token!==sequence)return;
   if(part.schema_version!==1||part.entity_id!==id||part.land?.length!==1||part.land[0].entity_id!==id)throw Error("Unexpected territory data");
   data={...manifest,...part};
  }
  if(token!==sequence)return;
  renderTerritory(id,placeId,writeURL);
 }catch(error){
  if(token!==sequence||error.name==="AbortError")return;
  if(entity)$("territory").value=entity.id;
  $("fit").disabled=!entity;$("place-search").disabled=!entity;
  if(!entity){$("zoom-in").disabled=true;$("zoom-out").disabled=true;}
  $("status").textContent="Could not load "+manifest.entities.find(e=>e.id===id).name+". "+(entity?"The previous map is still available.":"No map loaded.");
  retry=()=>choose(id,placeId,writeURL);
  $("retry").hidden=false;
 }
}
function renderTerritory(id,placeId,writeURL){
 const land=data.land[0];entity=data.entities.find(e=>e.id===id);
 $("territory").value=entity.id;$("name").textContent=entity.name+(entity.aliases.length?" ("+entity.aliases[0]+")":"");
 $("affiliation").replaceChildren(node("span",entity.kind==="self_governing_territory"?"Self-governing territory within the Kingdom of Denmark. ":"Norwegian territory. "),link("Legal status",entity.legal_source));
 map.replaceChildren();markers=[];home=boxFor(land.bbox);view=[...home];
 map.append(svg("path",{d:pathOf(land.geometry),class:"map-land"}));
 for(const f of data.environment.filter(r=>r.entity_id===entity.id&&r.layer==="ice"))map.append(svg("path",{d:pathOf(f.geometry),class:"map-ice"}));
 for(const p of data.places.filter(r=>r.entity_id===entity.id)){
  const dot=svg("circle",{cx:p.xy[0],cy:p.xy[1],class:"map-place"}),label=svg("text",{class:"map-label",visibility:"hidden"});
  label.textContent=p.name;dot.append(svg("title",{}));dot.firstChild.textContent=p.name;dot.addEventListener("click",()=>showPlace(p,true));map.append(dot,label);markers.push({dot,label,place:p});
 }
 selected=null;$("fit").disabled=false;$("place-search").disabled=false;
 $("place-search").value="";renderPlaces();showPopulation();update();
 const place=markers.find(m=>m.place.id===placeId)?.place||null;showPlace(place,!!place,false);
 $("status").textContent=entity.name+": generalized map and "+markers.length+" named locations. "+(data.environment.some(r=>r.entity_id===entity.id&&r.layer==="ice")?"Mapped glaciated areas shown.":"No glaciated polygons in this subset.");
 if(writeURL)write();
}
function restore(){const p=new URLSearchParams(location.search);return choose(p.get("entity")||"territory:NO-SV",p.get("place"),false)}
map.addEventListener("keydown",e=>{if(!view)return;const keys={"ArrowLeft":()=>pan(-view[2]*.12,0),"ArrowRight":()=>pan(view[2]*.12,0),"ArrowUp":()=>pan(0,-view[3]*.12),"ArrowDown":()=>pan(0,view[3]*.12),"+":()=>zoom(.7),"=":()=>zoom(.7),"-":()=>zoom(1/.7),"Home":fit};if(keys[e.key]){e.preventDefault();keys[e.key]()}})
map.addEventListener("pointerdown",e=>{if(!view||e.button!==0||e.target.classList.contains("map-place"))return;drag={id:e.pointerId,x:e.clientX,y:e.clientY};map.setPointerCapture(e.pointerId);map.classList.add("dragging")});
map.addEventListener("pointermove",e=>{if(!drag||drag.id!==e.pointerId)return;const r=map.getBoundingClientRect(),u=Math.max(view[2]/r.width,view[3]/r.height);pan((drag.x-e.clientX)*u,(drag.y-e.clientY)*u);drag.x=e.clientX;drag.y=e.clientY});
for(const event of ["pointerup","pointercancel","lostpointercapture"])map.addEventListener(event,()=>{drag=null;map.classList.remove("dragging")});
$("retry").onclick=()=>retry?.();$("fit").onclick=fit;$("zoom-in").onclick=()=>zoom(.7);$("zoom-out").onclick=()=>zoom(1/.7);
$("territory").onchange=e=>choose(e.target.value);$("place-search").oninput=renderPlaces;
addEventListener("popstate",()=>{if(manifest)restore()});addEventListener("resize",()=>{if(view)update()});
try{
 const response=await fetch("../data/north-atlantic.json");if(!response.ok)throw Error("Map data unavailable");
 manifest=await response.json();if(manifest.schema_version!==1||manifest.coverage.length!==4)throw Error("Unexpected map data");
 for(const id of manifest.coverage){const e=manifest.entities.find(e=>e.id===id);const o=node("option",e.name+(e.aliases.length?" ("+e.aliases[0]+")":""));o.value=e.id;$("territory").append(o)}
 for(const s of manifest.geometry_sources){const li=node("li");li.append(link(s.publisher+" · "+(s.layer||s.path?.split("/").pop()||"Map data")+" · "+s.scale,s.url));$("geometry-sources").append(li)}
 for(const e of manifest.entities.filter(e=>!manifest.coverage.includes(e.id))){const li=node("li");li.append(link(e.name+(e.aliases.length?" ("+e.aliases[0]+")":""),e.legal_source),node("p",e.antarctic_treaty_applies?"Norwegian Antarctic claim and dependency; Antarctic Treaty provisions apply. Not mapped here and no population observations are included.":"Norwegian dependency in the South Atlantic. Not mapped here and no population observations are included."));$("dependencies").append(li)}
 $("territory").disabled=false;await restore();
}catch(error){$("status").textContent="Could not load the North Atlantic map. Return to the Scandinavia map or reload this page.";console.error(error)}
