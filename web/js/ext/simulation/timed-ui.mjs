import {timedDefaults,upgradeTimed,validateTimed,timedRun,freightRun,sensitivity,timedDefinition,readTimedDefinition,referenceChecks} from "./timed-model.mjs";
import {canonical} from "./session.mjs";
import {targetCatalog,MAX_RESTRICTIONS} from "./restrictions.mjs";
const el=(tag,text,host)=>{const e=document.createElement(tag);if(text!==null)e.textContent=text;host.append(e);return e;};
const btn=(host,text,fn)=>{const b=el("button",text,host);b.type="button";b.className="chip";b.addEventListener("click",fn);return b;};
const num=(host,label,v,min,max,key)=>{const l=el("label",label,host),i=el("input",null,l);i.type="number";i.min=min;i.max=max;i.step=1;i.value=v;if(key)i.dataset.timedField=key;return i;};
const value=i=>i.value===""?NaN:Number(i.value);
function choose(host,label,options,current,key){const l=el("label",label,host),i=el("select",null,l);for(const [v,t] of options){const o=el("option",t,i);o.value=v;}i.value=current;if(key)i.dataset.timedField=key;return i;}
function table(host,heads,rows){const wrap=el("div",null,host);wrap.className="simulation-table-wrap";const t=el("table",null,wrap),h=el("tr",null,el("thead",null,t));for(const v of heads)el("th",v,h).scope="col";const b=el("tbody",null,t);for(const row of rows){const tr=el("tr",null,b);for(const v of row)el("td",String(v),tr);}}
import {mountServiceFunction} from "./service-function-ui.mjs";
let receiptPromise;
function loadReferenceContext(){receiptPromise??=fetch(new URL("reference-context.json",import.meta.url)).then(r=>{if(!r.ok)throw Error("Reference data unavailable");return r.json();}).catch(e=>{receiptPromise=null;throw e;});return receiptPromise;}
async function context(host,s){
 const box=el("details",null,host);el("summary","Published reference context and calibration limits",box);let loaded=false;
 box.addEventListener("toggle",async()=>{
  if(!box.open||loaded)return;loaded=true;const content=el("div","Loading reference records…",box);
  try{
   const receipt=await loadReferenceContext();content.replaceChildren();
   el("p","Published annual flows are historical movements, not capacity, spare capacity, demand per period or a measure of the hypothetical commodity. No conversion to experimental units is made.",content);
   for(const e of s.edges){const row=receipt.observations.find(o=>o.passenger.id===e.source_flow_id);if(!row)continue;
    const p=el("p",row.passenger.value.toLocaleString("en")+" passenger movements · "+row.freight.value.toLocaleString("en")+" tonnes · "+row.source.period+" · "+row.source.direction,content);
    el("span"," · "+row.passenger.id+" / "+row.freight.id,p);
    const a=el("a",row.source.publisher,content);a.href=row.source.url;a.target="_blank";a.rel="noopener noreferrer";
   }
   const checks=referenceChecks(s,receipt);
   for(const x of checks){el("p","Model "+x.model_min+" min vs published "+x.lower_min+"–"+x.upper_min+" min: "+(x.within_reference?"within reference":"outside reference")+". "+x.kind+".",content);const a=el("a",x.source_id,content);a.href=x.source_url;a.target="_blank";a.rel="noopener noreferrer";}
   if(!checks.length)el("p","No independent comparable travel-time reference available in this packet.",content);
   el("p","Empirical service capacity, observed delay distributions, commodity demand, inventory and dependency data are unavailable here. No calibrated forecast or confidence interval.",content);
  }catch(e){content.textContent=e.message;loaded=false;}
 });
}
export function mountTimed(host,s,identity,state){
 const name=id=>s.nodes.find(n=>n.id===id)?.name||id,edgeName=id=>{const e=s.edges.find(x=>x.id===id);return name(e.from)+" – "+name(e.to);};
 const root=el("details",null,host);root.className="simulation-network simulation-timed";root.open=!!state.timedOpen;el("summary","Timed experiments: disruption schedules and dependencies",root);
 let mounted=false;
 function mount(){
  if(mounted)return;mounted=true;
  el("p","Hypothetical dispatch and arrival periods. Whole-route capacity is reserved only when dispatching; later disruptions do not stop in-flight shipments. No timetables, actual queues, mid-route failures or forecasts.",root);
  const c=upgradeTimed(s,state.timedConfig||timedDefaults(s)),form=el("div",null,root);form.className="simulation-config";
  const fields={};
  for(const [key,label,min,max] of [["periods","Periods",1,48],["period_minutes","Minutes per period",15,1440],["threshold_min","Maximum route cost (min)",1,2880],["source_budget","Shared dispatch budget / period",0,10000]])fields[key]=num(form,label,c[key],min,max,key);
  el("h4","Destination assumptions and priority",root);
  const order=c.destinations.map(d=>({...d})),destHost=el("div",null,root);let destFields=[];
  function readDests(){return destFields.map(d=>({id:d.id,demand:value(d.demand),initial_stock:value(d.stock),request:value(d.request)}));}
  function renderDests(){destHost.replaceChildren();destFields=[];order.forEach((d,index)=>{const g=el("fieldset",null,destHost);g.className="simulation-destination";el("legend",(index+1)+". "+name(d.id),g);const f=el("div",null,g);f.className="simulation-config";destFields.push({id:d.id,demand:num(f,"Demand / period",d.demand,0,10000),stock:num(f,"Initial stock",d.initial_stock,0,10000),request:num(f,"Request / period",d.request,0,10000)});if(index>0)btn(g,"Move "+name(d.id)+" up",()=>{order.splice(0,order.length,...readDests());[order[index-1],order[index]]=[order[index],order[index-1]];renderDests();});});}
  renderDests();
  const schedules=el("details",null,root);el("summary","Configure connection schedules and limits",schedules);
  const edgeFields=s.edges.map(e=>{const g=el("fieldset",null,schedules);g.className="simulation-destination";el("legend",edgeName(e.id),g);return {id:e.id,base:num(g,"Normal capacity",c.edge_caps.find(n=>n.id===e.id).cap,0,10000)};});
  el("p","Restrict only modelled connections and explicitly associated services. Direction follows each connection’s stored from/to order. No physical infrastructure failure or complete service coverage is implied.",schedules);
  const targets=targetCatalog(s),targetKey=t=>t.kind+"|"+t.id;
  const labels={"connection":"Connection","service":"Service","station-terminal":"Station / terminal","service-area":"Service area"};
  const targetOptions=targets.map(t=>[targetKey(t),labels[t.kind]+": "+(t.kind==="connection"?edgeName(t.id):t.label)]);
  for(const kind of ["service","station-terminal","service-area"])if(!targets.some(t=>t.kind===kind))el("p",labels[kind]+": unavailable — no explicit membership in this exercise.",schedules);
  const restrictionHost=el("div",null,schedules),restrictionFields=[];
  const add=btn(schedules,"Add restriction",()=>{if(restrictionFields.length>=MAX_RESTRICTIONS)return;let i=1;while(restrictionFields.some(r=>r.id==="r"+i))i++;addRow({id:"r"+i,target:{kind:"connection",id:s.edges[0].id},direction:"both",start:1,end:2,restore:null,mode:"closed",extra_min:0,cap:0});});
  function addRow(r){
   const g=el("fieldset",null,restrictionHost);g.className="simulation-destination";g.dataset.restrictionId=r.id;el("legend","Restriction "+r.id,g);
   const f=el("div",null,g);f.className="simulation-config";
   const target=choose(f,"Target",targetOptions,targetKey(r.target),"restriction_target");
   const direction=choose(f,"Direction",[["both","Both / available directions"],["forward","Forward (from → to)"],["reverse","Reverse (to → from)"]],r.direction,"restriction_direction");
   const mode=choose(f,"Effect",[["closed","Closure"],["limited","Delay / capacity limit"]],r.mode,"restriction_mode");
   const start=num(f,"Start period (inclusive)",r.start,1,48,"restriction_start"),end=num(f,"End period (exclusive)",r.end,2,49,"restriction_end"),restore=num(f,"Restore early (optional period)",r.restore??"",2,49,"restriction_restore");
   const extra=num(f,"Extra minutes if limited",r.extra_min,0,720,"restriction_extra"),cap=num(f,"Capacity if limited",r.cap,0,10000,"restriction_cap");
   const detail=el("p","",g);
   function describe(){const t=targets.find(t=>targetKey(t)===target.value);detail.textContent=t?"Eligible model connections: "+t.edge_ids.map(id=>{const e=s.edges.find(e=>e.id===id);return name(e.from)+" → "+name(e.to);}).join("; "):"Unavailable target";direction.options[2].disabled=!t||t.edge_ids.some(id=>!s.edges.find(e=>e.id===id).bidirectional);extra.disabled=cap.disabled=mode.value==="closed";}
   target.addEventListener("change",describe);mode.addEventListener("change",describe);describe();
   const row={id:r.id,target,direction,mode,start,end,restore,extra,cap};restrictionFields.push(row);
   btn(g,"Remove "+r.id,()=>{restrictionFields.splice(restrictionFields.indexOf(row),1);g.remove();add.disabled=restrictionFields.length>=MAX_RESTRICTIONS;});
   add.disabled=restrictionFields.length>=MAX_RESTRICTIONS;
  }
  function renderRestrictions(items){restrictionHost.replaceChildren();restrictionFields.length=0;for(const r of items)addRow(r);add.disabled=restrictionFields.length>=MAX_RESTRICTIONS;}
  renderRestrictions(c.disruptions);
  el("p","Closures override delays and capacity limits. Overlapping delays add; the lowest applicable cap wins. Early restoration ends only the selected restriction. Edits are draft until Run, Save or Export.",schedules);
  const dependencies=el("details",null,root);el("summary","Optional stock-dependent service",dependencies);el("p","A connection is available for new dispatch only if the selected destination held enough stock at the end of the previous period (initial stock for period 1). This is an assumed dependency, not a real-world relationship. It also applies to the baseline.",dependencies);
  const depEdge=choose(dependencies,"Dependent connection",[["","No dependency"],...s.edges.map(e=>[e.id,edgeName(e.id)])],c.dependency?.edge_id??"","dep_edge"),depDest=choose(dependencies,"Required stock at destination",s.geography.destinations.map(id=>[id,name(id)]),c.dependency?.destination_id??s.geography.destinations[0],"dep_dest"),depMin=num(dependencies,"Minimum stock",c.dependency?.minimum_stock??5,0,10000,"dep_min");
  const actions=el("div",null,root);actions.className="chips";
  const status=el("p","",root);status.setAttribute("role","status");status.dataset.timedStatus="";
  const out=el("div",null,root);out.dataset.timedOutput="";
  const sensitivityOut=el("div",null,root);sensitivityOut.dataset.timedSensitivity="";
  let freightOut=null;
  if(s.id==="s02a2-oslo-bergen-rail"){
   const freightBox=el("details",null,root);freightBox.className="simulation-freight";el("summary","General freight waiting and delivery",freightBox);
   el("p","A hypothetical general-freight experiment on the selected rail network. Use applied timed settings as assumed tonnes: request is newly offered freight per period, demand is consumption, stock is initial inventory, and capacity and dispatch budget are tonnes per period. The rail travel times are passenger-service model costs, not measured freight times. No verified road or maritime alternative is included.",freightBox);
   const refs=el("p","Published freight context (not inputs): ",freightBox);for(const [label,url] of [["CargoNet regional service information","https://www.cargonet.no/en/services"],["SSB rail freight statistics","https://www.ssb.no/transport-og-reiseliv/landtransport/statistikk/jernbanetransport/"]]){const a=el("a",label,refs);a.href=url;a.target="_blank";a.rel="noopener noreferrer";el("span"," · ",refs);}el("span","Checked 29 November 2026. Neither source supplies available places, timed dispatch capacity or the model travel time.",refs);
   btn(freightBox,"Run freight backlog comparison",()=>{try{
    const next=state.timedConfig;if(!next)throw Error("Apply timed assumptions first.");
    const result=freightRun(s,next),b=result.baseline,i=result.intervention;
    freightOut.replaceChildren();el("h4","Applied freight assumptions",freightOut);
    el("p",next.periods+" periods of "+next.period_minutes+" minutes. Offered: "+i.offered+" assumed tonnes. Awaiting dispatch at horizon: "+b.waiting_dispatch+" → "+i.waiting_dispatch+" tonnes. In transit: "+b.in_transit+" → "+i.in_transit+". Arrived: "+b.arrived+" → "+i.arrived+". Unserved consumption: "+b.unmet+" → "+i.unmet+".",freightOut);
    table(freightOut,["Period","Offered","Waiting at origin","Dispatched","Arrived","Unmet consumption","Waiting baseline"],i.rows.map((row,k)=>{const sum=(r,key)=>r.destinations.reduce((n,d)=>n+d[key],0);return [row.period,sum(row,"offered"),sum(row,"waiting_dispatch"),sum(row,"dispatched"),sum(row,"arrived"),sum(row,"unmet"),sum(b.rows[k],"waiting_dispatch")];}));
    const routes=el("details",null,freightOut);el("summary","Inspect dispatched paths",routes);for(const row of i.rows){const p=el("p","Period "+row.period,routes),list=el("ul",null,routes);for(const d of row.destinations)for(const q of d.dispatches)el("li",name(d.id)+": "+q.amount+" tonnes · "+q.cost_min+" model min · arrives period "+q.arrival_period+" · "+q.path_edge_ids.map(id=>{const e=s.edges.find(x=>x.id===id);return name(e.from)+" – "+name(e.to);}).join(" / "),list);if(!list.children.length){list.remove();p.append(" · no dispatch");}}
    el("p","Conservation: "+i.offered+" offered = "+i.waiting_dispatch+" waiting + "+i.in_transit+" in transit + "+i.arrived+" arrived (assumed tonnes).",freightOut);
    el("p","Undispatched freight stays queued at origin. Reopening does not remove the queue; backlog falls only when available dispatch exceeds newly offered freight. In-transit freight is separate. Consumption shortfall is not backordered. Uses the existing graph solver with residual capacity and explicit destination priority. Where another path exists in the selected network, remaining freight may be assigned to it. No new alternative has been added to this rail-only exercise.",freightOut);
   }catch(e){freightOut.textContent=e.message;}});
   freightOut=el("div",null,freightBox);freightOut.dataset.freightOutput="";freightOut.setAttribute("role","status");
  }
  function read(){return validateTimed(s,{schema_version:2,...Object.fromEntries(Object.entries(fields).map(([k,i])=>[k,value(i)])),destinations:readDests(),edge_caps:edgeFields.map(e=>({id:e.id,cap:value(e.base)})),disruptions:restrictionFields.map(r=>{const t=targets.find(t=>targetKey(t)===r.target.value);return {id:r.id,target:{kind:t?.kind??"",id:t?.id??""},direction:r.direction.value,start:value(r.start),end:value(r.end),restore:r.restore.value===""?null:value(r.restore),mode:r.mode.value,extra_min:r.mode.value==="closed"?0:value(r.extra),cap:r.mode.value==="closed"?0:value(r.cap)};}),dependency:depEdge.value?{edge_id:depEdge.value,destination_id:depDest.value,minimum_stock:value(depMin)}:null});}
  function apply(next){next=upgradeTimed(s,next);for(const [k,i] of Object.entries(fields))i.value=next[k];order.splice(0,order.length,...next.destinations.map(d=>({...d})));renderDests();for(const e of edgeFields)e.base.value=next.edge_caps.find(d=>d.id===e.id).cap;renderRestrictions(next.disruptions);depEdge.value=next.dependency?.edge_id??"";depDest.value=next.dependency?.destination_id??s.geography.destinations[0];depMin.value=next.dependency?.minimum_stock??5;draw(next);}
  function draw(next){
   const result=timedRun(s,next);state.timedConfig=next;state.timedResult=result;state.timedSensitivity=null;out.replaceChildren();sensitivityOut.replaceChildren();if(freightOut)freightOut.replaceChildren();
   const b=result.baseline,i=result.intervention;
   el("h4","Applied assumptions · dispatch, arrivals and unmet demand",out);
   el("p",next.periods+" periods of "+next.period_minutes+" minutes · from "+name(s.geography.origin)+" to "+next.destinations.length+" selected destinations · threshold "+next.threshold_min+" min. All quantities are assumed units, not observed freight or passenger demand.",out);
   el("p","Unmet units: "+b.unmet+" baseline → "+i.unmet+" intervention. In transit at horizon: "+b.in_transit+" → "+i.in_transit+".",out);
   table(out,["Destination","Baseline unmet","Intervention unmet","Arrived","In transit","Stock"],i.destinations.map(d=>[name(d.id),b.destinations.find(x=>x.id===d.id).unmet,d.unmet,d.arrived,d.in_transit,d.end_stock]));
   const pick=choose(out,"Inspect intervention period",i.rows.map(r=>[String(r.period),"Period "+r.period]),"1","period");const periodOut=el("div",null,out);
   function drawPeriod(){
    const r=i.rows.find(x=>String(x.period)===pick.value),normal=b.rows.find(x=>x.period===r.period);periodOut.replaceChildren();
    const active=next.disruptions.filter(x=>r.period>=x.start&&r.period<Math.min(x.end,x.restore??x.end));
    const ended=next.disruptions.filter(x=>r.period>=Math.min(x.end,x.restore??x.end));
    const reach=row=>row.destinations.filter(d=>d.cost_min!==null).length;
    const sum=(row,k)=>row.destinations.reduce((total,d)=>total+d[k],0);
    const overview=el("p","Period "+r.period+" of "+next.periods+" · "+next.period_minutes+" min each. Paths available: "+reach(normal)+"/"+normal.destinations.length+" baseline → "+reach(r)+"/"+r.destinations.length+" intervention. Unmet units this period: "+sum(normal,"unmet")+" → "+sum(r,"unmet")+".",periodOut);
    overview.dataset.timedPeriodSummary="";overview.setAttribute("role","status");
    const recovery=el("p",active.length+" active restrictions; "+ended.length+" ended by this period. "+(active.length?"Some restrictions remain active.":ended.length?"Scheduled restrictions have ended; stock and deliveries may not have recovered.":"No scheduled restriction active yet.")+" The map continues to show the guided exercise or its separate preview.",periodOut);
    recovery.dataset.timedRecovery="";
    for(const x of active){
     const t=targets.find(t=>t.kind===x.target.kind&&t.id===x.target.id);
     el("p",x.id+": "+(t.kind==="connection"?edgeName(t.id):t.label)+" · "+x.direction+" · "+(x.mode==="closed"?"closure":x.extra_min+" extra min, cap "+x.cap)+" · ends before period "+Math.min(x.end,x.restore??x.end),periodOut);
    }
    el("p","Dependency blocked: "+(r.dependency_blocked?"Yes":"No")+". Dispatch budget used: "+(r.source_budget-r.unused_budget)+"/"+r.source_budget+" assumed units. Paths above "+next.threshold_min+" min are not eligible for dispatch; a path may still exist even with no dispatch.",periodOut);
    for(const d of r.destinations){
     const n=normal.destinations.find(x=>x.id===d.id),cost=x=>x.cost_min===null?"No path in selected network":x.cost_min+" min";
     const outcome=d.cost_min===null?"No path in selected network":d.cost_min>next.threshold_min?"Above cost limit":n.cost_min===null?"Path now available":JSON.stringify(n.path_edge_ids)!==JSON.stringify(d.path_edge_ids)?"Different path":"Same path";
     el("p",name(d.id)+": "+cost(n)+" → "+cost(d)+" · "+outcome+".",periodOut);
    }
    table(periodOut,["Destination","Dispatched","Arrival period","Arrived","Unmet","Stock"],r.destinations.map(d=>[name(d.id),d.dispatched,d.arrival_period??"–",d.arrived,d.unmet,d.end_stock]));
    table(periodOut,["Connection","State","Used","Shared limit","Forward / reverse cap","Active restrictions"],r.edges.map(e=>[edgeName(e.id),e.reason,e.used,e.limit,e.forward?e.forward.cap+" / "+e.reverse.cap:"–",e.restriction_ids?.join(", ")||"–"]));
   }
   pick.value=String(Math.min(next.periods,state.timedPeriod||1));
   pick.addEventListener("change",()=>{state.timedPeriod=Number(pick.value);drawPeriod();});drawPeriod();
  }
  function run(){try{draw(read());status.textContent="Timed experiment calculated.";}catch(e){status.textContent=e.message;}}
  btn(actions,"Run timed experiment",run);btn(actions,"Reset timed assumptions",()=>{apply(timedDefaults(s));status.textContent="Timed assumptions reset.";});
  btn(actions,"Run sensitivity grid",()=>{try{const next=read();draw(next);const result=sensitivity(s,next);state.timedSensitivity=result;el("h4","Sensitivity · 9 assumption combinations",sensitivityOut);el("p","Demand and dispatch budgets at 50%, 100%, 150% of configured values (rounded down and capped at 10,000 per input). This is a deterministic assumption range, not probability or statistical confidence.",sensitivityOut);el("p","Change in unmet units ranges from "+result.min_delta+" to "+result.max_delta+".",sensitivityOut);table(sensitivityOut,["Budget %","Demand %","Baseline unmet","Intervention unmet","Change"],result.cases.map(x=>[x.budget_pct,x.demand_pct,x.baseline_unmet,x.intervention_unmet,x.delta_unmet]));status.textContent="Sensitivity calculated.";}catch(e){status.textContent=e.message;}});
  const key="nordicciv.timed.v2:"+s.id,legacyKey="nordicciv.timed.v1:"+s.id;
  btn(actions,"Save timed experiment",()=>{try{const next=read();draw(next);localStorage.setItem(key,canonical(timedDefinition(s,identity,next)));status.textContent="Timed experiment saved.";}catch(e){status.textContent=e.message;}});
  btn(actions,"Load timed experiment",()=>{try{const raw=localStorage.getItem(key)??localStorage.getItem(legacyKey);if(!raw||raw.length>32768)throw Error("No compatible timed experiment");const next=readTimedDefinition(s,identity,JSON.parse(raw));apply(next);status.textContent=next.schema_version===2?"Timed experiment loaded.":"Timed experiment loaded; legacy windows migrated to typed connections.";}catch(e){status.textContent=e.message;}});
  btn(actions,"Export timed experiment",()=>{try{const next=read();draw(next);const url=URL.createObjectURL(new Blob([canonical(timedDefinition(s,identity,next))],{type:"application/json"}));const a=el("a",null,document.body);a.href=url;a.download=s.id+"-timed.json";a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}catch(e){status.textContent=e.message;}});
  const il=el("label","Import timed experiment",root),input=el("input",null,il);input.type="file";input.accept=".json,application/json";input.addEventListener("change",async()=>{const epoch=state.viewEpoch;try{const f=input.files[0];if(!f||f.size>32768)throw Error("Invalid or oversized experiment");const next=readTimedDefinition(s,identity,JSON.parse(await f.text()));if(!root.isConnected||state.viewEpoch!==epoch||root.closest('[hidden]'))return;apply(next);status.textContent=next.schema_version===2?"Timed experiment imported.":"Timed experiment imported; legacy windows migrated to typed connections.";}catch(e){if(root.isConnected)status.textContent=e.message;}});
  draw(c);context(root,s);
 }
 root.addEventListener("toggle",()=>{if(root.isConnected){state.timedOpen=root.open;if(root.open)mount();}});if(root.open)mount();
 mountServiceFunction(host,s,loadReferenceContext);
}
