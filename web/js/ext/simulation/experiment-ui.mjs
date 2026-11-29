import {defaults,validateConfig,definition,readDefinition,experiment} from "./experiments.mjs";
import {canonical} from "./session.mjs";
const phaseName={baseline:"Normal",closed:"Closed",limited:"Limited",restored:"Restored"};
const el=(tag,text,host)=>{const e=document.createElement(tag);if(text!==null)e.textContent=text;host.append(e);return e;};
const button=(host,label,fn)=>{const b=el("button",label,host);b.type="button";b.className="chip";b.addEventListener("click",fn);return b;};
const cost=v=>v===null?"No path":v+" min";
export function mountExperiment(host,s,identity,state,redraw){
 const details=el("details",null,host);details.className="simulation-experiment";details.open=state.open;
 details.addEventListener("toggle",()=>{if(details.isConnected)state.open=details.open;});
 el("summary","Experiment: accessibility and supply",details);
 el("p","Experimental assumptions only. Configure one selected destination and a hypothetical service change. All stock and flow quantities are assumed, not NordicCiv observations.",details);
 const config=state.config||defaults(s),form=el("div",null,details);form.className="simulation-config";const inputs={};
 function select(key,label,options){const l=el("label",label,form),i=el("select",null,l);i.dataset.experimentField=key;for(const [v,t] of options){const o=el("option",t,i);o.value=v;}i.value=config[key];inputs[key]=i;}
 function number(key,label,min,max){const l=el("label",label,form),i=el("input",null,l);i.type="number";i.min=min;i.max=max;i.step=1;i.value=config[key];i.dataset.experimentField=key;inputs[key]=i;}
 select("destination","Destination",s.geography.destinations.map(id=>[id,s.nodes.find(n=>n.id===id).name]));
 number("threshold_min","Maximum model cost (min)",1,1440);
 number("limited_extra_min","Assumed limited-service extra (min)",0,720);
 number("periods","Abstract periods",1,24);
 number("intervention_period","Intervention starts (period)",1,24);
 number("restoration_period","Restoration starts (period; periods + 1 = none)",2,25);
 select("intervention","Hypothetical service state",[["closed","Closed"],["limited","Limited service"]]);
 number("dispatch","Assumed dispatch (units/period)",0,10000);
 number("demand","Assumed consumption demand (units/period)",0,10000);
 number("initial_stock","Assumed initial stock (units)",0,10000);
 const actions=el("div",null,details);actions.className="chips";
 const status=el("p","",details);status.setAttribute("role","status");status.dataset.experimentStatus="";
 const output=el("div",null,details);output.dataset.experimentOutput="";
 function table(head,rows){const t=el("table",null,output),h=el("tr",null,el("thead",null,t));for(const v of head)el("th",v,h).scope="col";const b=el("tbody",null,t);for(const row of rows){const tr=el("tr",null,b);for(const v of row)el("td",String(v),tr);}}
 function draw(c,clearPreview=true){
  const result=experiment(s,c);output.replaceChildren();if(clearPreview){state.preview=null;redraw();}
  el("h4","Same-destination accessibility",output);
  el("p","Compare costs and selected destinations within "+c.threshold_min+" minutes. The original observations and exercise history remain unchanged.",output);
  table(["Service","Target cost","Within threshold","Destinations within"],Object.entries(result.comparison).map(([phase,x])=>[phaseName[phase],cost(x.cost_min),x.within_threshold?"Yes":"No",x.destinations_within+"/"+x.total]));
  const normal=result.comparison.baseline,closed=result.comparison.closed;
  if(normal.path_edge_ids?.includes(s.event.edge_id))el("p",closed.cost_min===null?"No modelled alternative path to this same destination after closure.":"An alternative path to this same destination remains in the model (not a verified itinerary).",output);
  else if(normal.cost_min!==null)el("p","The baseline path to this destination does not use the selected service connection.",output);
  el("h4","Experimental supply balance",output);
  el("p","One commodity; delivery is instantaneous each abstract period if a path meets the cost threshold. No real capacity, delivery time, queues, backorders or inventory data. Unmet demand is not carried forward.",output);
  const b=result.baseline,i=result.intervention;
  el("p","Unmet units: "+b.unmet+" baseline → "+i.unmet+" intervention. End stock: "+b.end_stock+" → "+i.end_stock+". Delivered: "+b.delivered+" → "+i.delivered+".",output);
  table(["Period","Service","Delivered","Unmet","Stock"],i.rows.map(x=>[x.period,phaseName[x.phase],x.delivered,x.unmet,x.end_stock]));
  const previewLabel=el("label","Preview period on map",output),preview=el("select",null,previewLabel);preview.dataset.experimentPreview="";
  const exerciseOption=el("option","Show exercise state",preview);exerciseOption.value="";for(const row of i.rows){const o=el("option","Period "+row.period+" · "+phaseName[row.phase],preview);o.value=String(row.period);}
  preview.value=state.preview?String(state.preview.period):"";
  preview.addEventListener("change",()=>{const row=i.rows.find(x=>String(x.period)===preview.value);state.preview=row?{period:row.period,phase:row.phase,destination:c.destination,path:result.comparison[row.phase].path_edge_ids}:null;redraw();});
  el("p","Map preview changes only the overlay; the exercise actions and history are unchanged.",output);
  state.config=c;state.result=result;
 }
 function read(){return validateConfig(s,Object.fromEntries(Object.entries(inputs).map(([k,i])=>[k,i.type==="number"?(i.value===""?NaN:Number(i.value)):i.value])));}
 function run(){try{draw(read());status.textContent="Experiment calculated.";}catch(e){status.textContent=e.message;}}
 function apply(c){for(const [k,i] of Object.entries(inputs))i.value=c[k];draw(c);}
 button(actions,"Run experiment",run);
 button(actions,"Reset assumptions",()=>{apply(defaults(s));status.textContent="Assumptions reset.";});
 const key="nordicciv.experiment.v1:"+s.id;
 button(actions,"Save experiment",()=>{try{const c=read();draw(c);localStorage.setItem(key,canonical(definition(s,identity,c)));status.textContent="Experiment saved.";}catch(e){status.textContent=e.message;}});
 button(actions,"Load experiment",()=>{try{const raw=localStorage.getItem(key);if(!raw||raw.length>16384)throw Error("No compatible saved experiment");apply(readDefinition(s,identity,JSON.parse(raw)));status.textContent="Experiment loaded.";}catch(e){status.textContent=e.message;}});
 button(actions,"Export experiment",()=>{try{const c=read();draw(c);const url=URL.createObjectURL(new Blob([canonical(definition(s,identity,c))],{type:"application/json"}));const a=el("a",null,document.body);a.href=url;a.download=s.id+"-experiment.json";a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);}catch(e){status.textContent=e.message;}});
 const label=el("label","Import experiment",details),file=el("input",null,label);file.type="file";file.accept=".json,application/json";
 file.addEventListener("change",async()=>{try{const epoch=state.viewEpoch;const f=file.files[0];if(!f||f.size>16384)throw Error("Invalid or oversized experiment");const c=readDefinition(s,identity,JSON.parse(await f.text()));if(!details.isConnected||state.viewEpoch!==epoch)return;apply(c);status.textContent="Experiment imported.";}catch(e){if(details.isConnected)status.textContent=e.message;}});
 for(const input of Object.values(inputs))input.addEventListener("input",()=>{status.textContent="Settings changed. Run experiment to update results.";});
 draw(config,false);
}
