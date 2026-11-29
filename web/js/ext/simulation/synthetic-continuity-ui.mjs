import {continuityDefaults,continuityRun} from "./synthetic-continuity.mjs";
const el=(tag,text,host)=>{const n=document.createElement(tag);if(text!==null)n.textContent=text;host.append(n);return n;};
export function mountSyntheticContinuity(host){
 const root=el("details",null,host);root.className="simulation-synthetic-continuity";el("summary","Fictional regional continuity over time",root);
 let mounted=false;
 root.addEventListener("toggle",()=>{
  if(!root.open||mounted)return;mounted=true;
  el("p","Fictional region A · 8 periods of 60 minutes. Transport brings abstract input tokens to a fictional community service. Each consumed token provides one service unit by assumption. No actual geography, infrastructure, stock, service dependency or recovery forecast is represented.",root);
  el("p","Transport is interrupted from period 2, followed by one limited period. Stock already present or in transit can support the service. Normal transport reopening and service recovery are different outcomes.",root);
  const d=continuityDefaults(),form=el("div",null,root);form.className="simulation-config";
  const labels={initial_stock:"Initial abstract input stock",offered:"New input tokens offered per period",capacity:"Normal transport tokens per period",demand:"Service demand per period",threshold:"Minimum service threshold",closure_periods:"Interrupted periods (1–4)",limited_capacity:"Limited transport tokens per period"};
  const fields=new Map();for(const [key,label] of Object.entries(labels)){const l=el("label",label,form),i=el("input",null,l);i.type="number";i.min=key==="closure_periods"?"1":"0";i.max=key==="closure_periods"?"4":"1000";i.step="1";i.value=d[key];i.dataset.continuityField=key;fields.set(key,i);}
  const b=el("button","Run fictional continuity comparison",root);b.type="button";b.className="chip";
  const status=el("p","",root);status.setAttribute("role","status");status.dataset.continuityStatus="";
  const out=el("div",null,root);out.dataset.continuityOutput="";
  for(const i of fields.values())i.addEventListener("input",()=>{status.textContent="Inputs changed. Run the comparison to update the previous results.";});
  function draw(){try{const c={version:1};for(const [key,i] of fields)c[key]=i.value===""||!i.validity.valid?NaN:Number(i.value);const r=continuityRun(c);out.replaceChildren();el("h4","Applied fictional continuity assumptions",out);
   const applied=el("p",Object.entries(labels).map(([key,label])=>label+": "+r.config[key]).join(" · "),out);applied.dataset.continuityApplied="";
   el("p","All comparisons read baseline → intervention. Transport labels describe the intervention restriction schedule, not available capacity.",out);
   el("p","Unserved service units over all periods: "+r.baseline_unserved+" baseline → "+r.intervention_unserved+" intervention. In-transit input tokens at horizon: "+r.baseline_in_transit+" → "+r.intervention_in_transit+".",out);
   const list=el("ol",null,out);for(const row of r.rows){const n=el("li",null,list);el("strong","Period "+row.period+" · scheduled restriction: "+row.transport_state,n);el("p","Input arrivals "+row.baseline.arrived+" → "+row.intervention.arrived+" · End stock "+row.baseline.end_stock+" → "+row.intervention.end_stock+".",n);el("p","Service provision "+row.baseline.provision+" → "+row.intervention.provision+" · Threshold "+(row.baseline.threshold_met?"met":"not met")+" → "+(row.intervention.threshold_met?"met":"not met")+" · Unserved "+row.baseline.unserved+" → "+row.intervention.unserved+".",n);}
   el("p","New offers not dispatched in this exercise are not carried forward; the separate freight backlog experiment covers waiting freight. Service demand is not backordered. Arrival and consumption use the existing timed stock model. Threshold applies to service units, not transport capacity. Values are scenario assumptions; no real-world dependency or empirical calibration.",out);
   const source=el("details",null,out);el("summary","Method and provenance",source);for(const p of r.provenance){const row=el("p",p.kind+" · "+p.date+" · "+p.limitation,source);if(/^https:\/\//.test(p.source)){const a=el("a"," Source",row);a.href=p.source;a.target="_blank";a.rel="noopener noreferrer";}}
   status.textContent="Fictional assumptions applied.";
  }catch(e){status.textContent=e.message+" Previous results remain unchanged.";}}
  b.onclick=draw;draw();
 });
}
