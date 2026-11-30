import {mountSyntheticContinuity} from "./synthetic-continuity-ui.mjs";
import {assessServiceFunction,syntheticServiceExample} from "./service-function.mjs";

const el=(tag,text,host)=>{const n=document.createElement(tag);if(text!==null)n.textContent=text;host.append(n);return n;};
const display=v=>v===null?"Unknown":String(v);
const fields=[["threshold","Minimum service threshold"],["demand","Demand"],["baseline","Normal provision"],["disruption","Disrupted provision"],["recovery","Recovered provision"]];
export function mountServiceFunction(host,scenario,loadReferenceContext){
 const root=el("details",null,host);root.className="simulation-service-function";
 el("summary","Service continuity: fictional example",root);
 let mounted=false;
 root.addEventListener("toggle",()=>{
  if(!root.open||mounted)return;mounted=true;
  const fixture=syntheticServiceExample();
  el("p","Fictional region A · supply continuity · population unknown · 60-minute periods. This example is separate from the transport exercise. It does not describe a real region, an actual dependency or a recovery forecast.",root);
  el("p","All values are assumed service units per period. Leave a value blank to mark it unknown. Zero means no units, not missing data.",root);
  const form=el("div",null,root);form.className="simulation-config";
  const inputs=new Map();
  for(const [key,label] of fields){const l=el("label",label,form),i=el("input",null,l);i.type="number";i.min="0";i.max="10000000";i.step="1";i.value=fixture[key].value??fixture[key].provision.value;i.dataset.functionField=key;inputs.set(key,i);}
  const action=el("button","Apply service assumptions",root);action.type="button";action.className="chip";
  const status=el("p","",root);status.setAttribute("role","status");status.dataset.functionStatus="";
  const out=el("div",null,root);out.dataset.functionOutput="";
  const provenance=el("details",null,root);el("summary","Sources and applied assumptions",provenance);
  const sourceBody=el("div",null,provenance);
  function draw(){
   try{
    const config=syntheticServiceExample();
    if([...inputs.values()].some(i=>i.value===""&&!i.validity.badInput))config.provenance.push({id:"unknown-input",kind:"unavailable",source:"User left a fictional input unknown",date:"2026-11-29",coverage:"Fictional region A only",rights:"No third-party data",limitation:"No value or estimate supplied."});
    for(const [key,i] of inputs){if(i.validity.badInput||!i.validity.valid)throw Error("Enter a whole number from 0 to 10,000,000 or leave the field blank.");const q={value:i.value===""?null:Number(i.value),unit:config.unit,source_id:i.value===""?"unknown-input":"fictional-assumptions"};if(key==="disruption"||key==="recovery")config[key]={provision:q};else config[key]=q;}
    const result=assessServiceFunction(config);out.replaceChildren();sourceBody.replaceChildren();
    el("h4","Applied service assumptions",out);
    el("p","Minimum threshold: "+display(config.threshold.value)+" · demand: "+display(config.demand.value)+" service units per period.",out);
    const list=el("ul",null,out);
    for(const row of result.rows){const item=el("li",null,list),phase={baseline:"Normal service",disruption:"Disrupted service",recovery:"Assumed recovery"}[row.phase];el("strong",phase,item);el("div","Provision: "+display(row.provision)+" · threshold "+(row.threshold_met===null?"unknown":row.threshold_met?"met":"not met")+".",item);el("div","Unserved demand: "+display(row.unserved)+" · demand covered: "+(row.demand_coverage===null?"Unknown":Math.round(row.demand_coverage*1000)/10+"%")+".",item);}
    el("p","Meeting the threshold does not necessarily satisfy all demand. Coverage is unknown when demand is zero or unavailable.",out);
    el("p","Model: "+result.model+" · scope: "+config.scope.id+" · "+config.period_minutes+" minutes.",sourceBody);
    for(const [key,label] of fields){const q=key==="disruption"||key==="recovery"?config[key].provision:config[key];el("p",label+": "+display(q.value)+" · "+q.source_id,sourceBody);}
    for(const p of result.config.provenance){const item=el("p",p.id+" · "+p.kind+" · "+p.date+" · "+p.coverage+" · "+p.rights+" · "+p.limitation,sourceBody);if(/^https:\/\//.test(p.source)){const a=el("a"," Source",item);a.href=p.source;a.target="_blank";a.rel="noopener noreferrer";}else el("span"," · "+p.source,item);}
    status.textContent="Service assumptions applied.";
   }catch(e){status.textContent=e.message+" Previous applied results remain unchanged.";}
  }
  action.addEventListener("click",draw);draw();
  const context=el("details",null,root);el("summary","Published transport context (not model inputs)",context);let contextLoaded=false;
  context.addEventListener("toggle",async()=>{
   if(!context.open||contextLoaded)return;contextLoaded=true;const body=el("div","Loading published observations…",context);
   try{
    const receipt=await loadReferenceContext();body.replaceChildren();
    const flowIds=new Set(scenario.edges.map(e=>e.source_flow_id).filter(Boolean));
    const rows=receipt.observations.filter(o=>flowIds.has(o.passenger.id)&&o.source.license==="CC BY 4.0");
    el("p","These published annual movements and freight totals belong to the selected transport exercise, not fictional region A. They are not seats, spare capacity, demand per period, or evidence of a service dependency. No conversion is made.",body);
    if(!rows.length)el("p","No matching explicitly licensed observation in this small context sample.",body);
    for(const row of rows){const p=el("p",row.source.period+" · "+row.passenger.value.toLocaleString("en")+" passenger movements · "+row.freight.value.toLocaleString("en")+" tonnes · "+row.source.direction+" directions · "+row.passenger.id+" / "+row.freight.id+" · "+row.source.publisher+" · CC BY 4.0. ",body);const a=el("a","Source table",p);a.href=row.source.url;a.target="_blank";a.rel="noopener noreferrer";}
   }catch(e){body.textContent="Published context unavailable.";contextLoaded=false;context.addEventListener("toggle",()=>body.remove(),{once:true});}
  });
 });
 mountSyntheticContinuity(host);
}
