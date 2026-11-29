import {passengerRun,passengerSensitivity,passengerDefinition,readPassengerDefinition} from "./passenger-model.mjs";
import {canonical,digest} from "./session.mjs";
import {passengerCrosswalk,flightId,sourceLinks} from "./passenger-crosswalk.mjs";
import {timedDefaults,upgradeTimed} from "./timed-model.mjs";
const el=(tag,text,host)=>{const n=document.createElement(tag);if(text!==null)n.textContent=text;host.append(n);return n;};
export function mountPassenger(host,s,identity,state,onMap){
 mountPassengerPanel(host,s,identity,state,false,onMap);
 if(s.id==="s02a2-oslo-stockholm-rail")mountPassengerPanel(host,s,identity,state,true,onMap);
}
function mountPassengerPanel(host,rail,identity,state,multimodal,onMap){
 const s=multimodal?passengerCrosswalk(rail):rail;
 if(s.id!=="s02a2-oslo-stockholm-rail")return;
 const root=el("details",null,host);root.className=multimodal?"simulation-passenger-multimodal":"simulation-passenger";el("summary",multimodal?"Passenger journeys: air and rail":"Passenger journeys and backlog",root);
 let mounted=false;
 root.addEventListener("toggle",()=>{
  if(!root.open||mounted)return;mounted=true;
  el("p",multimodal?"Oslo S to Stockholm C · one direction. Representative air and rail service comparison; no synchronized timetable or observed capacity. Air itinerary uses 19 + 90 (assumed) + 60 + 30 (assumed) + 18 minutes. Normal model path is the lowest cost path. All passenger quantities are hypothetical.":"Oslo S to Stockholm C · one direction. The selected network contains rail only. No verified aviation alternative or terminal transfer is available in this exercise. All passenger demand, capacity and competing occupancy are assumptions, not annual traffic figures.",root);
  if(multimodal){const sources=el("details",null,root);el("summary","Service and interchange crosswalk · checked 29 November 2026",sources);for(const [name,url] of sourceLinks){const p=el("p",null,sources),a=el("a",name,p);a.href=url;a.target="_blank";a.rel="noopener noreferrer";}el("p","Airport rail access and airport states are distinct model nodes. Transfer allowances are scenario assumptions; no terminal layout, synchronized departures, available seats or actual capacity are established.",sources);}
  el("p","Uses the applied timed restriction schedule (or its default). Applying below explicitly treats its capacity limits as assumed passenger places per period; stock assumptions and dispatch budgets are not reused.",root);
  const form=el("div",null,root);form.className="simulation-config";
  let schedule=null;if(multimodal){const l=el("label","Hypothetical disruption",form);schedule=el("select",null,l);for(const [v,t] of [["air","Direct flight unavailable (periods 2–5, bounded by horizon)"],["rail","Use applied rail restriction schedule"]]){const o=el("option",t,schedule);o.value=v;}}
  function number(parent,label,value,min,max,key){const l=el("label",label,parent),i=el("input",null,l);i.type="number";i.value=value;i.min=min;i.max=max;i.step=1;i.dataset.passengerField=key;return i;}
  const demand=number(form,"New passengers per period",10,0,10000,"demand"),choice=number(form,"Willing to use a different model path (%)",50,0,100,"choice"),patience=number(form,"Maximum waiting periods before cancellation",8,1,48,"patience");
  const edges=s.edges.map(e=>{const g=el("fieldset",null,root);g.className="simulation-destination";el("legend",s.nodes.find(n=>n.id===e.from).name+" – "+s.nodes.find(n=>n.id===e.to).name,g);const grid=el("div",null,g);grid.className="simulation-config";return {id:e.id,cap:number(grid,"Normal shared passenger capacity",20,0,10000,"cap"),forward:number(grid,"Competing forward occupancy",5,0,10000,"forward"),reverse:number(grid,"Competing reverse occupancy",0,0,10000,"reverse")};});
  const run=el("button","Apply passenger assumptions",root);run.type="button";run.className="chip";
  const status=el("p","",root);status.setAttribute("role","status");status.dataset.passengerStatus="";
  const out=el("div",null,root);out.dataset.passengerOutput="";
  const sensitivity=el("button","Run passenger sensitivity grid",root);sensitivity.type="button";sensitivity.className="chip";sensitivity.disabled=true;
  const sensitivityOut=el("div",null,root);sensitivityOut.dataset.passengerSensitivity="";let applied=null,revision=0;
  const portable=el("div",null,root);
  el("p","Export the applied assumptions, including their restriction schedule. Import restores those assumptions without changing the timed experiment or guided session. Apply passenger assumptions again to use the current timed schedule.",portable);
  const exportBtn=el("button","Export passenger assumptions",portable);exportBtn.type="button";exportBtn.className="chip";exportBtn.disabled=true;
  const il=el("label","Import passenger assumptions",portable),fileInput=el("input",null,il);fileInput.type="file";fileInput.accept=".json,application/json";fileInput.dataset.passengerImport="";
  root.addEventListener("input",()=>{revision++;});
  const read=i=>i.value===""||!i.validity.valid?NaN:Number(i.value);
  function draw(imported=null){
   try{
    const timed=imported?null:upgradeTimed(rail,state.timedConfig||timedDefaults(rail));
    const restrictions=imported?null:multimodal&&schedule.value==="air"?(timed.periods>=2?[{id:"r1",target:{kind:"connection",id:flightId},direction:"forward",start:2,end:Math.min(6,timed.periods+1),restore:null,mode:"closed",cap:0,extra_min:0}]:[]):timed.disruptions;
    const cfg=imported??{version:1,destination:"station:stockholm-c",periods:timed.periods,period_minutes:timed.period_minutes,threshold_min:timed.threshold_min,demand:read(demand),alternative_pct:read(choice),max_wait_periods:read(patience),edge_caps:edges.map(e=>({id:e.id,cap:read(e.cap),occupied_forward:read(e.forward),occupied_reverse:read(e.reverse)})),disruptions:restrictions};
    const r=passengerRun(s,cfg),b=r.baseline,i=r.intervention;
    if(imported){demand.value=cfg.demand;choice.value=cfg.alternative_pct;patience.value=cfg.max_wait_periods;for(const e of edges){const cap=cfg.edge_caps.find(x=>x.id===e.id);e.cap.value=cap.cap;e.forward.value=cap.occupied_forward;e.reverse.value=cap.occupied_reverse;}}
    revision++;applied=r.config;exportBtn.disabled=false;sensitivity.disabled=false;sensitivityOut.replaceChildren();out.replaceChildren();
    el("h4","Applied passenger assumptions",out);
    el("p",cfg.periods+" periods of "+cfg.period_minutes+" minutes · "+(imported?"imported passenger schedule":multimodal&&schedule.value==="air"?"hypothetical air closure":state.timedConfig?"applied timed schedule":"default timed schedule")+" · "+cfg.disruptions.length+" restrictions · route cost limit "+cfg.threshold_min+" min.",out);
    el("p","Normal path: "+r.normal_path.cost_min+" min · "+r.normal_path.path_edge_ids.map(id=>s.edges.find(e=>e.id===id).connection_type).join(" / ")+".",out);
    el("p","New passengers: "+b.generated+" · Completed journeys: "+b.completed+" baseline → "+i.completed+" intervention.",out);
    el("p","Waiting at horizon: "+b.waiting+" → "+i.waiting+" · In transit: "+b.in_transit+" → "+i.in_transit+" · Cancelled: "+b.cancelled+" → "+i.cancelled+".",out);
    el("p","Alternative-path dispatches: "+b.alternative+" → "+i.alternative+". Additional travel passenger-minutes (above normal path): "+b.additional_travel_passenger_minutes+" → "+i.additional_travel_passenger_minutes+". Waiting passenger-minutes before dispatch: "+b.waiting_passenger_minutes_before_dispatch+" → "+i.waiting_passenger_minutes_before_dispatch+".",out);
    const wrap=el("div",null,out);wrap.className="simulation-table-wrap";const table=el("table",null,wrap),thead=el("thead",null,table),head=el("tr",null,thead);
    for(const h of ["Period","New","Dispatched","Arrived","Waiting","Cancelled","In transit"]){const th=el("th",h,head);th.scope="col";}
    const body=el("tbody",null,table);
    for(const row of i.rows){const tr=el("tr",null,body);for(const v of [row.period,row.new_demand,row.dispatched,row.arrived,row.waiting,row.cancelled,row.in_transit])el("td",String(v),tr);}
    el("p","Intervention period rows. Passengers count once per journey, not once per leg. Remaining passengers wait until their assumed patience expires; passengers in transit are not counted as completed. Background occupancy is given priority and reported separately by the model. Whole-path capacity is reserved at dispatch, not during later periods. This is not a timetable or forecast.",out);
    const inspection=el("details",null,out);el("summary","Inspect shared capacity and competing occupancy",inspection);
    const label=el("label","Intervention period",inspection),pick=el("select",null,label);
    for(const row of i.rows){const opt=el("option",String(row.period),pick);opt.value=String(row.period);}
    const detail=el("div",null,inspection);
    function inspect(){detail.replaceChildren();const row=i.rows.find(r=>String(r.period)===pick.value);for(const e of row.edges){const edge=s.edges.find(x=>x.id===e.id),name=id=>s.nodes.find(n=>n.id===id).name;el("p",name(edge.from)+" – "+name(edge.to)+": shared cap "+e.limit+", competing occupancy served "+e.background+", competing occupancy unserved "+e.background_unserved+", available before focal allocation "+(e.limit-e.background)+", focal places used "+e.used+", remaining "+e.remaining+".",detail);}}
    pick.addEventListener("change",inspect);inspect();
    if(multimodal&&onMap){el("p","Map preview only: solid = dispatched passengers; short dashes = no effective shared capacity; dots = no passengers dispatched on that connection. Schematic connections, not actual travel routes. Select Return to guided map or click the map to exit.",inspection);const map=el("button","Show selected period on map",inspection);map.type="button";map.className="chip";map.onclick=()=>onMap({period:Number(pick.value),graph:s,row:i.rows[Number(pick.value)-1]});const clear=el("button","Return to guided map",inspection);clear.type="button";clear.className="chip";clear.onclick=()=>onMap(null);}
    if(multimodal&&onMap)onMap(null);
    status.textContent=imported?"Passenger assumptions imported.":"Passenger assumptions applied.";
   }catch(e){status.textContent=e.message+" Previous applied results remain unchanged.";}
  }
  sensitivity.addEventListener("click",()=>{if(!applied)return;try{const cases=passengerSensitivity(s,applied);sensitivityOut.replaceChildren();el("h4","Sensitivity of applied assumptions",sensitivityOut);el("p","Nine combinations: 50%, 100%, 150% of demand and normal shared capacity. Normal capacity stays at least as large as reserved competing occupancy. Intervention caps, preferences and waiting limits stay fixed. Rounded down and bounded to 10,000. These are assumption combinations, not probabilities or confidence intervals.",sensitivityOut);const list=el("ul",null,sensitivityOut);for(const row of cases)el("li",row.demand_pct+"% demand / "+row.capacity_pct+"% capacity: "+row.baseline_completed+" → "+row.intervention_completed+" completed; "+row.waiting+" waiting; "+row.cancelled+" cancelled; "+row.in_transit+" in transit.",list);}catch(e){status.textContent=e.message;}});
  const definitionIdentity=()=>multimodal?digest(canonical({rail_sha256:identity,crosswalk:s})):Promise.resolve(identity);
  exportBtn.addEventListener("click",async()=>{try{if(!applied)return;const epoch=state.viewEpoch,rev=revision,snapshot=applied,hash=await definitionIdentity();if(!root.isConnected||state.viewEpoch!==epoch||revision!==rev)return;const url=URL.createObjectURL(new Blob([canonical(passengerDefinition(s,hash,snapshot))],{type:"application/json"}));const a=el("a",null,document.body);a.href=url;a.download=s.id+(multimodal?"-multimodal":"")+"-passenger.json";a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}catch(e){status.textContent=e.message;}});
  fileInput.addEventListener("change",async()=>{const epoch=state.viewEpoch,rev=++revision;try{const f=fileInput.files[0];if(!f||f.size>32768)throw Error("Invalid or oversized passenger definition");const next=readPassengerDefinition(s,await definitionIdentity(),JSON.parse(await f.text()));if(!root.isConnected||state.viewEpoch!==epoch||revision!==rev||root.closest("[hidden]"))return;draw(next);}catch(e){if(root.isConnected&&state.viewEpoch===epoch&&revision===rev)status.textContent=e.message+" Previous applied results remain unchanged.";}finally{if(revision===rev||revision===rev+1)fileInput.value="";}});
  if(multimodal&&onMap)root.addEventListener("toggle",()=>{if(!root.open)onMap(null);});
  run.addEventListener("click",()=>draw());draw();
 });
}
