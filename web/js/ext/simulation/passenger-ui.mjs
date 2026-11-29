import {passengerRun} from "./passenger-model.mjs";
import {timedDefaults,upgradeTimed} from "./timed-model.mjs";
const el=(tag,text,host)=>{const n=document.createElement(tag);if(text!==null)n.textContent=text;host.append(n);return n;};
export function mountPassenger(host,s,state){
 if(s.id!=="s02a2-oslo-stockholm-rail")return;
 const root=el("details",null,host);root.className="simulation-passenger";el("summary","Passenger journeys and backlog",root);
 let mounted=false;
 root.addEventListener("toggle",()=>{
  if(!root.open||mounted)return;mounted=true;
  el("p","Oslo S to Stockholm C · one direction. The selected network contains rail only. No verified aviation alternative or terminal transfer is available in this exercise. All passenger demand, capacity and competing occupancy are assumptions, not annual traffic figures.",root);
  el("p","Uses the applied timed restriction schedule (or its default). Applying below explicitly treats its capacity limits as assumed passenger places per period; stock assumptions and dispatch budgets are not reused.",root);
  const form=el("div",null,root);form.className="simulation-config";
  function number(parent,label,value,min,max,key){const l=el("label",label,parent),i=el("input",null,l);i.type="number";i.value=value;i.min=min;i.max=max;i.step=1;i.dataset.passengerField=key;return i;}
  const demand=number(form,"New passengers per period",10,0,10000,"demand"),choice=number(form,"Willing to use a different model path (%)",50,0,100,"choice"),patience=number(form,"Maximum waiting periods before cancellation",8,1,48,"patience");
  const edges=s.edges.map(e=>{const g=el("fieldset",null,root);g.className="simulation-destination";el("legend",s.nodes.find(n=>n.id===e.from).name+" – "+s.nodes.find(n=>n.id===e.to).name,g);const grid=el("div",null,g);grid.className="simulation-config";return {id:e.id,cap:number(grid,"Normal shared passenger capacity",20,0,10000,"cap"),forward:number(grid,"Competing forward occupancy",5,0,10000,"forward"),reverse:number(grid,"Competing reverse occupancy",0,0,10000,"reverse")};});
  const run=el("button","Apply passenger assumptions",root);run.type="button";run.className="chip";
  const status=el("p","",root);status.setAttribute("role","status");status.dataset.passengerStatus="";
  const out=el("div",null,root);out.dataset.passengerOutput="";
  const read=i=>i.value===""||!i.validity.valid?NaN:Number(i.value);
  function draw(){
   try{
    const timed=upgradeTimed(s,state.timedConfig||timedDefaults(s));
    const cfg={version:1,destination:"station:stockholm-c",periods:timed.periods,period_minutes:timed.period_minutes,threshold_min:timed.threshold_min,demand:read(demand),alternative_pct:read(choice),max_wait_periods:read(patience),edge_caps:edges.map(e=>({id:e.id,cap:read(e.cap),occupied_forward:read(e.forward),occupied_reverse:read(e.reverse)})),disruptions:timed.disruptions};
    const r=passengerRun(s,cfg),b=r.baseline,i=r.intervention;out.replaceChildren();
    el("h4","Applied passenger assumptions",out);
    el("p",cfg.periods+" periods of "+cfg.period_minutes+" minutes · "+(state.timedConfig?"applied timed schedule":"default timed schedule")+" · "+cfg.disruptions.length+" restrictions · route cost limit "+cfg.threshold_min+" min.",out);
    el("p","New passengers: "+b.generated+" · Completed journeys: "+b.completed+" baseline → "+i.completed+" intervention.",out);
    el("p","Waiting at horizon: "+b.waiting+" → "+i.waiting+" · In transit: "+b.in_transit+" → "+i.in_transit+" · Cancelled: "+b.cancelled+" → "+i.cancelled+".",out);
    el("p","Alternative-path dispatches: "+b.alternative+" → "+i.alternative+". Additional travel passenger-minutes (above normal path): "+b.additional_travel_passenger_minutes+" → "+i.additional_travel_passenger_minutes+". Waiting passenger-minutes before dispatch: "+b.waiting_passenger_minutes_before_dispatch+" → "+i.waiting_passenger_minutes_before_dispatch+".",out);
    const wrap=el("div",null,out);wrap.className="simulation-table-wrap";const table=el("table",null,wrap),thead=el("thead",null,table),head=el("tr",null,thead);
    for(const h of ["Period","New","Dispatched","Arrived","Waiting","Cancelled","In transit"]){const th=el("th",h,head);th.scope="col";}
    const body=el("tbody",null,table);
    for(const row of i.rows){const tr=el("tr",null,body);for(const v of [row.period,row.new_demand,row.dispatched,row.arrived,row.waiting,row.cancelled,row.in_transit])el("td",String(v),tr);}
    el("p","Intervention period rows. Passengers count once per journey, not once per leg. Remaining passengers wait until their assumed patience expires; passengers in transit are not counted as completed. Background occupancy is given priority and reported separately by the model. Whole-path capacity is reserved at dispatch, not during later periods. This is not a timetable or forecast.",out);
    status.textContent="Passenger assumptions applied.";
   }catch(e){status.textContent=e.message+" Previous applied results remain unchanged.";}
  }
  run.addEventListener("click",draw);draw();
 });
}
