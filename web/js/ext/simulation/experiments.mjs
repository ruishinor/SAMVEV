// S04–S08: bounded exploratory calculations using the existing graph evaluator.
import {evaluate} from "./reference.mjs";
const PHASES=["baseline","closed","limited","restored"];
const fields=["destination","threshold_min","limited_extra_min","periods","intervention_period","restoration_period","intervention","dispatch","demand","initial_stock"];
const exact=(v,keys)=>v!==null&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
const bounded=(v,min,max)=>Number.isSafeInteger(v)&&v>=min&&v<=max;
export function defaults(s){
 return {destination:s.geography.destinations[0],threshold_min:s.metrics.thresholds_min.at(-1),limited_extra_min:s.event.limited_service_extra_min,periods:8,intervention_period:2,restoration_period:6,intervention:"closed",dispatch:10,demand:10,initial_stock:20};
}
export function validateConfig(s,c){
 if(!exact(c,fields)||!s.geography.destinations.includes(c.destination)||!bounded(c.threshold_min,1,1440)||!bounded(c.limited_extra_min,0,720)||!bounded(c.periods,1,24)||!bounded(c.intervention_period,1,c.periods)||!bounded(c.restoration_period,c.intervention_period+1,c.periods+1)||!["closed","limited"].includes(c.intervention)||!["dispatch","demand","initial_stock"].every(k=>bounded(c[k],0,10000))) throw Error("Invalid settings. Restoration must follow intervention; use periods + 1 for no restoration.");
 return {...c};
}
export function definition(s,identity,c){
 return {version:1,model:"bounded-stock-flow/v1",scenario:{id:s.id,sha256:identity},config:validateConfig(s,c)};
}
export function readDefinition(s,identity,d){
 if(!exact(d,["version","model","scenario","config"])||d.version!==1||d.model!=="bounded-stock-flow/v1"||!exact(d.scenario,["id","sha256"])||d.scenario.id!==s.id||d.scenario.sha256!==identity)throw Error("Incompatible experiment definition");
 return validateConfig(s,d.config);
}
export function compare(s,c){
 c=validateConfig(s,c);const configured={...s,event:{...s.event,limited_service_extra_min:c.limited_extra_min}};
 return Object.fromEntries(PHASES.map(phase=>{
  const out=evaluate(configured,phase),target=out.destinations.find(d=>d.id===c.destination);
  return [phase,{cost_min:target.cost_min,path_edge_ids:target.path_edge_ids,within_threshold:target.cost_min!==null&&target.cost_min<=c.threshold_min,reachable:out.reachable_count,total:out.destination_count,destinations_within:out.destinations.filter(d=>d.cost_min!==null&&d.cost_min<=c.threshold_min).length}];
 }));
}
// Each abstract period begins with an instantaneous assumed delivery if a path
// meets the cost threshold. No travel time, queues, capacity sharing or backorders.
export function experiment(s,c){
 c=validateConfig(s,c);const phases=compare(s,c);
 function run(baseline){
  let stock=c.initial_stock,unmet=0,delivered=0,served=0;const rows=[];
  for(let period=1;period<=c.periods;period++){
   const phase=baseline||period<c.intervention_period?"baseline":period<c.restoration_period?c.intervention:"restored";
   const arrival=phases[phase].within_threshold?c.dispatch:0,start_stock=stock,available=stock+arrival,consumed=Math.min(available,c.demand),shortfall=c.demand-consumed;
   stock=available-consumed;unmet+=shortfall;delivered+=arrival;served+=consumed;
   rows.push({period,phase,start_stock,delivered:arrival,served:consumed,unmet:shortfall,end_stock:stock});
  }
  return {rows,delivered,served,unmet,end_stock:stock};
 }
 return {comparison:phases,baseline:run(true),intervention:run(false)};
}
export function sourceRecord(s,n){
 if(n.kind==="port"&&n.coordinate_source){const src=s.provenance.sources.find(x=>x.id===n.coordinate_source);return {kind:"statistical-port / operator terminal anchor",id:n.id,path:n.source_entity.path,url:src?.url??null,municipality:n.municipality_id};}
 if(n.kind==="port")return {kind:"repository-port",id:n.id.slice(5),path:"web/data/infrastructure.json",municipality:n.municipality_id};
 if(n.kind==="airport"||n.kind==="airport_transfer_state")return {kind:n.physical_node_id?"logical-transfer":"repository-airport",id:n.source_entity.id,path:n.source_entity.path,municipality:n.municipality_id};
 if(n.kind==="station"){const src=s.provenance.sources.find(x=>x.id===n.coordinate_source);return {kind:"approximate-station-anchor",id:n.source_entity.id,url:src?.url??null,municipality:n.municipality_id};}
 throw Error("Unsupported source node");
}
export function edgeSources(s,e){
 if(e.source_flow_id){const refs=[{kind:"published-observation-reference",id:e.source_flow_id,path:"web/data/transport.json"}];const src=s.provenance.sources?.find(x=>x.id===e.cost_source)||s.provenance.operator;if(src)refs.push({kind:"representative crossing duration",id:src.id,url:src.url,publisher:src.publisher});return refs;}
 if(e.connection_type==="transfer")return [{kind:"experimental-transfer-assumption"}];
 return (e.source_ids||[]).map(id=>{const src=s.provenance.sources.find(x=>x.id===id);return {kind:"documented-service-reference",id,url:src?.url??null,publisher:src?.publisher??null};});
}
