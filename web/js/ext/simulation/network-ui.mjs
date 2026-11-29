import {redundancy,allocate,allocationDefaults,validateAllocation,allocationDefinition,readAllocationDefinition} from "./network-analysis.mjs";
import {canonical} from "./session.mjs";
const el=(tag,text,host)=>{const e=document.createElement(tag);if(text!==null)e.textContent=text;host.append(e);return e;};
const btn=(host,text,fn)=>{const b=el("button",text,host);b.type="button";b.className="chip";b.addEventListener("click",fn);return b;};
const fmt=v=>v===null?"No path":v+" min";
const phaseName={baseline:"Normal",closed:"Closed",limited:"Limited",restored:"Restored"};
function table(host,heads,rows){
 const wrap=el("div",null,host);wrap.className="simulation-table-wrap";const t=el("table",null,wrap),h=el("tr",null,el("thead",null,t));
 for(const v of heads)el("th",v,h).scope="col";
 const body=el("tbody",null,t);for(const row of rows){const tr=el("tr",null,body);for(const v of row)el("td",String(v),tr);}
}
function field(host,label,value,min,max,key){
 const l=el("label",label,host),i=el("input",null,l);i.type="number";i.min=min;i.max=max;i.step=1;i.value=value;if(key)i.dataset.networkField=key;return i;
}
const val=i=>i.value===""?NaN:Number(i.value);
function details(host,title,state,key){
 const d=el("details",null,host);d.open=!!state[key];d.addEventListener("toggle",()=>{if(d.isConnected)state[key]=d.open;});el("summary",title,d);return d;
}
export function mountNetwork(host,s,identity,state){
 const name=id=>s.nodes.find(n=>n.id===id)?.name||id;
 const edgeName=id=>{const e=s.edges.find(e=>e.id===id);return name(e.from)+" – "+name(e.to);};
 const network=details(host,"Network: accessibility and redundancy",state,"networkOpen");network.className="simulation-network";
 el("p","Each selected connection is removed separately. Results apply only to this service graph; they do not measure regional isolation, real infrastructure criticality or population affected.",network);
 const threshold=field(network,"Accessibility threshold (min)",state.networkThreshold??s.metrics.thresholds_min.at(-1),1,1440,"threshold");
 const nstatus=el("p","",network);nstatus.setAttribute("role","status");
 const nout=el("div",null,network);nout.dataset.networkOutput="";
 function drawNetwork(){
  try{const result=redundancy(s,val(threshold));state.networkThreshold=val(threshold);state.networkResult=result;nout.replaceChildren();
   el("h4","Single-connection removal",nout);
   table(nout,["Removed connection","Selected destination","Cost","Lost threshold"],result.failures.flatMap(f=>f.destinations.map(d=>[edgeName(f.edge),name(d.id),fmt(d.cost_min),d.loses_threshold?"Yes":"No"])));
   el("h4","Destination dependence in this graph",nout);
   table(nout,["Destination","Normal cost","Removals losing path","Removals losing threshold"],result.perDestination.map(d=>[name(d.id),fmt(d.cost_min),d.failures_losing_path.length,d.failures_losing_threshold.length]));
   el("h4","Threshold sensitivity",nout);
   table(nout,["Minutes","Normal","Exercise closure"],result.sensitivity.map(t=>[t.threshold_min,t.baseline+"/"+t.total,t.closure+"/"+t.total]));
   const m=el("details",null,nout);el("summary","Pairwise normal-service model costs",m);const first=result.accessMatrix[0].destinations;
   table(m,["From",...first.map(d=>name(d.destination))],result.accessMatrix.map(row=>[name(row.origin),...row.destinations.map(d=>fmt(d.cost_min))]));
   el("p","Pairwise costs exclude timetables, boarding and unmodelled transfers. Distinct destinations do not constitute substitute paths.",nout);
   nstatus.textContent="Network comparison calculated.";
  }catch(e){nstatus.textContent=e.message;}
 }
 btn(network,"Calculate network comparison",drawNetwork);drawNetwork();
 const d=details(host,"Supply: shared capacity and destination priorities",state,"allocationOpen");d.className="simulation-network";
 el("p","Hypothetical quantities only, not ship, road, rail or airport capacities. One commodity, one origin; delivery is instantaneous in each abstract period. Destinations are served in the explicit order below. Each uses its shortest path, subject to shared source and connection limits. No rerouting on saturation, backorders or optimization.",d);
 const c=state.allocationConfig||allocationDefaults(s),form=el("div",null,d);form.className="simulation-config";
 const fields={};
 for(const [key,label,min,max] of [["threshold_min","Maximum cost (min)",1,1440],["periods","Abstract periods",1,24],["intervention_period","Intervention starts",1,24],["restoration_period","Restoration starts (periods + 1 = none)",2,25],["source_budget","Shared dispatch budget / period",0,10000],["limited_extra_min","Limited-service extra (min)",0,720],["limited_edge_cap","Limited-service connection cap",0,10000]])fields[key]=field(form,label,c[key],min,max,key);
 const il=el("label","Intervention",form),intervention=el("select",null,il);
 for(const [v,t] of [["closed","Closed"],["limited","Limited service"]]){const o=el("option",t,intervention);o.value=v;}intervention.value=c.intervention;
 el("h4","Destination order and assumptions",d);
 const destHost=el("div",null,d),order=c.destinations.map(x=>({...x}));let destinationFields=[];
 function readDests(){return destinationFields.map(x=>({id:x.id,demand:val(x.demand),initial_stock:val(x.stock),request:val(x.request)}));}
 function renderDestinations(){
  destHost.replaceChildren();destinationFields=[];
  order.forEach((x,index)=>{
   const group=el("fieldset",null,destHost);group.className="simulation-destination";el("legend",(index+1)+". "+name(x.id),group);
   const fields=el("div",null,group);fields.className="simulation-config";
   const demand=field(fields,"Demand / period",x.demand,0,10000),stock=field(fields,"Initial stock",x.initial_stock,0,10000),request=field(fields,"Dispatch request / period",x.request,0,10000);
   destinationFields.push({id:x.id,demand,stock,request});
   if(index>0)btn(group,"Move "+name(x.id)+" up",()=>{order.splice(0,order.length,...readDests());[order[index-1],order[index]]=[order[index],order[index-1]];renderDestinations();});
  });
 }
 renderDestinations();
 const capDetails=el("details",null,d);el("summary","Assumed connection limits per period",capDetails);
 const capFields=c.edge_caps.map(x=>({id:x.id,input:field(capDetails,edgeName(x.id),x.cap,0,10000)}));
 const actions=el("div",null,d);actions.className="chips";
 const status=el("p","",d);status.setAttribute("role","status");status.dataset.allocationStatus="";
 const out=el("div",null,d);out.dataset.allocationOutput="";
 function read(){return validateAllocation(s,{...Object.fromEntries(Object.entries(fields).map(([k,i])=>[k,val(i)])),intervention:intervention.value,destinations:readDests(),edge_caps:capFields.map(x=>({id:x.id,cap:val(x.input)}))});}
 function apply(next){
  for(const [k,i] of Object.entries(fields))i.value=next[k];intervention.value=next.intervention;
  order.splice(0,order.length,...next.destinations.map(x=>({...x})));renderDestinations();
  for(const x of capFields)x.input.value=next.edge_caps.find(e=>e.id===x.id).cap;
  draw(next);
 }
 function draw(next){
  const result=allocate(s,next);state.allocationConfig=next;state.allocationResult=result;out.replaceChildren();
  const b=result.baseline,i=result.intervention;
  el("h4","Allocation outcomes",out);
  el("p","Unmet units: "+b.unmet+" baseline → "+i.unmet+" intervention; delivered "+b.delivered+" → "+i.delivered+".",out);
  table(out,["Destination","Baseline unmet","Intervention unmet","Intervention stock"],i.destinations.map(x=>[name(x.id),b.destinations.find(y=>y.id===x.id).unmet,x.unmet,x.end_stock]));
  const label=el("label","Inspect intervention period",out),select=el("select",null,label);select.dataset.allocationPeriod="";
  for(const row of i.rows){const o=el("option","Period "+row.period+" · "+phaseName[row.phase],select);o.value=row.period;}
  const periodOut=el("div",null,out);
  function period(){const row=i.rows.find(x=>String(x.period)===select.value);periodOut.replaceChildren();el("p","Shared budget: "+(row.source_budget-row.unused_budget)+"/"+row.source_budget+" used.",periodOut);
   table(periodOut,["Destination","Requested","Delivered","Unmet","Stock"],row.allocations.map(x=>[name(x.id),x.requested,x.delivered,x.unmet,x.end_stock]));
   table(periodOut,["Connection","Used","Assumed cap"],row.edges.map(x=>[edgeName(x.id),x.used,x.limit]));
  }
  select.addEventListener("change",period);period();
 }
 btn(actions,"Run allocation",()=>{try{draw(read());status.textContent="Allocation calculated.";}catch(e){status.textContent=e.message;}});
 btn(actions,"Reset allocation",()=>{apply(allocationDefaults(s));status.textContent="Allocation reset.";});
 const key="nordicciv.allocation.v1:"+s.id;
 btn(actions,"Save allocation",()=>{try{const next=read();draw(next);localStorage.setItem(key,canonical(allocationDefinition(s,identity,next)));status.textContent="Allocation saved.";}catch(e){status.textContent=e.message;}});
 btn(actions,"Load allocation",()=>{try{const raw=localStorage.getItem(key);if(!raw||raw.length>32768)throw Error("No compatible saved allocation");apply(readAllocationDefinition(s,identity,JSON.parse(raw)));status.textContent="Allocation loaded.";}catch(e){status.textContent=e.message;}});
 draw(c);
}
