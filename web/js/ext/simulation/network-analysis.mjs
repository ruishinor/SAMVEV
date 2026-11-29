// P2/P3: bounded scenario analysis; existing graph evaluator remains authoritative.
import {evaluate,shortestPaths,activeEdges,validate} from "./reference.mjs";
const exact=(v,keys)=>v!==null&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
const integer=(v,min,max)=>Number.isSafeInteger(v)&&v>=min&&v<=max;
const ids=s=>s.geography.destinations;
const phases=["baseline","closed","limited","restored"];
const within=(cost,threshold)=>cost!==null&&cost<=threshold;
const diff=(a,b)=>a===null||b===null?null:b-a;
const byId=(a,b)=>a<b?-1:a>b?1:0;
export function redundancy(s,threshold){
 validate(s);if(!integer(threshold,1,1440))throw Error("Invalid accessibility threshold");
 const normal=evaluate(s,"baseline"),baseline=normal.destinations;
 const failures=[...s.edges].sort((a,b)=>byId(a.id,b.id)).map(edge=>{
  const altered={...s,event:{...s.event,edge_id:edge.id}};
  const out=evaluate(altered,"closed");
  return {edge:edge.id,destinations:out.destinations.map((d,i)=>({id:d.id,cost_min:d.cost_min,path_edge_ids:d.path_edge_ids,delta_min:diff(baseline[i].cost_min,d.cost_min),loses_path:baseline[i].cost_min!==null&&d.cost_min===null,loses_threshold:within(baseline[i].cost_min,threshold)&&!within(d.cost_min,threshold)}))};
 });
 const perDestination=baseline.map(d=>({id:d.id,cost_min:d.cost_min,failures_losing_path:failures.filter(f=>f.destinations.find(n=>n.id===d.id).loses_path).map(f=>f.edge),failures_losing_threshold:failures.filter(f=>f.destinations.find(n=>n.id===d.id).loses_threshold).map(f=>f.edge)}));
 const thresholds=[...new Set([...s.metrics.thresholds_min,threshold])].sort((a,b)=>a-b);
 const sensitivity=thresholds.map(t=>({threshold_min:t,baseline:baseline.filter(d=>within(d.cost_min,t)).length,closure:evaluate(s,"closed").destinations.filter(d=>within(d.cost_min,t)).length,total:baseline.length}));
 const origin=s.geography.origin;
 const origins=[origin,...ids(s)];
 const accessMatrix=origins.map(id=>({origin:id,destinations:origins.map(destination=>({destination,cost_min:shortestPaths(s,"baseline",id)[destination].cost_min}))}));
 return {threshold_min:threshold,failures,perDestination,sensitivity,accessMatrix};
}
const configFields=["threshold_min","periods","intervention_period","restoration_period","intervention","source_budget","limited_extra_min","limited_edge_cap","destinations","edge_caps"];
export function allocationDefaults(s){
 return {threshold_min:Math.min(1440,s.metrics.thresholds_min.at(-1)),periods:8,intervention_period:2,restoration_period:6,intervention:"closed",source_budget:15,limited_extra_min:s.event.limited_service_extra_min,limited_edge_cap:5,destinations:ids(s).map(id=>({id,demand:10,initial_stock:20,request:10})),edge_caps:[...s.edges].sort((a,b)=>byId(a.id,b.id)).map(e=>({id:e.id,cap:15}))};
}
export function validateAllocation(s,c){
 validate(s);
 if(!exact(c,configFields)||!integer(c.threshold_min,1,1440)||!integer(c.periods,1,24)||!integer(c.intervention_period,1,c.periods)||!integer(c.restoration_period,c.intervention_period+1,c.periods+1)||!["closed","limited"].includes(c.intervention)||!integer(c.limited_extra_min,0,720)||!integer(c.source_budget,0,10000)||!integer(c.limited_edge_cap,0,10000))throw Error("Invalid allocation settings; restoration must follow intervention");
 if(!Array.isArray(c.destinations)||c.destinations.length!==ids(s).length||new Set(c.destinations.map(d=>d?.id)).size!==ids(s).length||c.destinations.some(d=>!exact(d,["id","demand","initial_stock","request"])||!ids(s).includes(d.id)||!["demand","initial_stock","request"].every(k=>integer(d[k],0,10000))))throw Error("Invalid destination inputs");
 if(!Array.isArray(c.edge_caps)||c.edge_caps.length!==s.edges.length||new Set(c.edge_caps.map(e=>e?.id)).size!==s.edges.length||c.edge_caps.some(e=>!exact(e,["id","cap"])||!s.edges.some(n=>n.id===e.id)||!integer(e.cap,0,10000)))throw Error("Invalid connection limits");
 return {...c,destinations:c.destinations.map(d=>({...d})),edge_caps:c.edge_caps.map(e=>({...e})).sort((a,b)=>byId(a.id,b.id))};
}
export function allocationDefinition(s,identity,c){
 return {version:1,model:"bounded-priority-allocation/v1",scenario:{id:s.id,sha256:identity},config:validateAllocation(s,c)};
}
export function readAllocationDefinition(s,identity,d){
 if(!exact(d,["version","model","scenario","config"])||d.version!==1||d.model!=="bounded-priority-allocation/v1"||!exact(d.scenario,["id","sha256"])||d.scenario.id!==s.id||d.scenario.sha256!==identity)throw Error("Incompatible allocation definition");
 return validateAllocation(s,d.config);
}
// Fixed priority order; choose unconstrained shortest path first, then apply shared
// source budget and connection caps. No reroute on saturation or optimization.
// A bidirectional edge shares one abstract capacity pool in both directions.
// Each period is independent in capacity, instantaneous arrival, no backorders.
export function allocate(s,config){
 const c=validateAllocation(s,config);
 const configured={...s,event:{...s.event,limited_service_extra_min:c.limited_extra_min}};
 const routes=Object.fromEntries(phases.map(phase=>[phase,shortestPaths(configured,phase)]));
 const available=Object.fromEntries(phases.map(phase=>[phase,new Set(activeEdges(configured,phase).map(e=>e.id))]));
 const baseCaps=new Map(c.edge_caps.map(e=>[e.id,e.cap]));
 function run(normal){
  const stocks=new Map(c.destinations.map(d=>[d.id,d.initial_stock])),totals=new Map(c.destinations.map(d=>[d.id,{id:d.id,delivered:0,served:0,unmet:0}]));
  const rows=[];let delivered=0,served=0,unmet=0;
  for(let period=1;period<=c.periods;period++){
   const phase=normal||period<c.intervention_period?"baseline":period<c.restoration_period?c.intervention:"restored";
   let remaining=c.source_budget;
   const caps=new Map(c.edge_caps.map(({id,cap})=>[id,!available[phase].has(id)?0:phase==="limited"&&id===s.event.edge_id?Math.min(cap,c.limited_edge_cap):cap]));
   const allocations=[];
   for(const d of c.destinations){
    const route=routes[phase][d.id],eligible=within(route.cost_min,c.threshold_min);
    const path=route.path_edge_ids??[];
    const amount=eligible?Math.min(d.request,remaining,...path.map(id=>caps.get(id))):0;
    remaining-=amount;if(eligible)for(const id of path)caps.set(id,caps.get(id)-amount);
    const start_stock=stocks.get(d.id),consumed=Math.min(start_stock+amount,d.demand),shortfall=d.demand-consumed,end_stock=start_stock+amount-consumed;
    stocks.set(d.id,end_stock);
    const t=totals.get(d.id);t.delivered+=amount;t.served+=consumed;t.unmet+=shortfall;
    delivered+=amount;served+=consumed;unmet+=shortfall;
    allocations.push({id:d.id,cost_min:route.cost_min,path_edge_ids:route.path_edge_ids,eligible,requested:d.request,delivered:amount,served:consumed,unmet:shortfall,start_stock,end_stock});
   }
   const edges=c.edge_caps.map(({id})=>{const limit=!available[phase].has(id)?0:phase==="limited"&&id===s.event.edge_id?Math.min(baseCaps.get(id),c.limited_edge_cap):baseCaps.get(id);return {id,limit,used:limit-caps.get(id)};});
   rows.push({period,phase,source_budget:c.source_budget,unused_budget:remaining,allocations,edges});
  }
  return {rows,delivered,served,unmet,destinations:c.destinations.map(d=>({...totals.get(d.id),end_stock:stocks.get(d.id)}))};
 }
 return {baseline:run(true),intervention:run(false)};
}
