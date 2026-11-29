// Bounded timetable-free dispatch/arrival experiment. Inputs are assumptions.
import {shortestPathsWithCosts,shortestPathsWithDirectionalCosts,validate} from "./reference.mjs";
import {allocationDefaults} from "./network-analysis.mjs";
import {validateRestrictions,upgradeRestrictions,compileRestrictions,effectiveEdge} from "./restrictions.mjs";
const exact=(v,keys)=>v!==null&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
const int=(v,lo,hi)=>Number.isSafeInteger(v)&&v>=lo&&v<=hi;
const sorted=(a,b)=>a.id<b.id?-1:a.id>b.id?1:0;
const fields=["periods","period_minutes","threshold_min","source_budget","destinations","edge_caps","disruptions","dependency"];
export function timedDefaults(s){
 const c=allocationDefaults(s);
 return {periods:8,period_minutes:60,threshold_min:1440,source_budget:c.source_budget,destinations:c.destinations,edge_caps:c.edge_caps,disruptions:[{id:s.event.edge_id,start:2,end:6,mode:"closed",extra_min:0,cap:0}],dependency:null};
}
export function validateTimed(s,c){
 validate(s);const ds=s.geography.destinations,es=s.edges.map(e=>e.id);
 const typed=c?.schema_version===2;
 if(!exact(c,typed?[...fields,"schema_version"]:fields)||!int(c.periods,1,48)||!int(c.period_minutes,15,1440)||!int(c.threshold_min,1,2880)||!int(c.source_budget,0,10000))throw Error("Invalid experiment horizon, time step, threshold or dispatch budget.");
 if(!Array.isArray(c.destinations)||c.destinations.length!==ds.length||new Set(c.destinations.map(d=>d?.id)).size!==ds.length||c.destinations.some(d=>!exact(d,["id","demand","initial_stock","request"])||!ds.includes(d.id)||!["demand","initial_stock","request"].every(k=>int(d[k],0,10000))))throw Error("Invalid destination inputs.");
 if(!Array.isArray(c.edge_caps)||c.edge_caps.length!==es.length||new Set(c.edge_caps.map(e=>e?.id)).size!==es.length||c.edge_caps.some(e=>!exact(e,["id","cap"])||!es.includes(e.id)||!int(e.cap,0,10000)))throw Error("Invalid connection caps.");
 if(!typed&&(!Array.isArray(c.disruptions)||c.disruptions.length>es.length||new Set(c.disruptions.map(e=>e?.id)).size!==c.disruptions.length||c.disruptions.some(e=>!exact(e,["id","start","end","mode","extra_min","cap"])||!es.includes(e.id)||!int(e.start,1,c.periods)||!int(e.end,e.start+1,c.periods+1)||!["closed","limited"].includes(e.mode)||!int(e.extra_min,0,720)||!int(e.cap,0,10000)||(e.mode==="closed"&&(e.cap!==0||e.extra_min!==0)))))throw Error("Invalid disruption: one window per connection, end strictly after start.");
 if(c.dependency!==null&&(!exact(c.dependency,["edge_id","destination_id","minimum_stock"])||!es.includes(c.dependency.edge_id)||!ds.includes(c.dependency.destination_id)||!int(c.dependency.minimum_stock,0,10000)))throw Error("Invalid stock dependency.");
 return {...c,destinations:c.destinations.map(d=>({...d})),edge_caps:c.edge_caps.map(e=>({...e})).sort(sorted),disruptions:typed?validateRestrictions(s,c.disruptions,c.periods):c.disruptions.map(e=>({...e})).sort(sorted),dependency:c.dependency?{...c.dependency}:null};
}
export function upgradeTimed(s,c){const v=validateTimed(s,c);return v.schema_version===2?v:validateTimed(s,{...v,schema_version:2,disruptions:upgradeRestrictions(v.disruptions)});}
export function timedDefinition(s,identity,c){const config=validateTimed(s,c),version=config.schema_version===2?2:1;return {version,model:"bounded-timed-dispatch/v"+version,scenario:{id:s.id,sha256:identity},config};}
export function readTimedDefinition(s,identity,d){
 if(!exact(d,["version","model","scenario","config"])||![1,2].includes(d.version)||d.model!=="bounded-timed-dispatch/v"+d.version||(d.config?.schema_version===2?2:1)!==d.version||!exact(d.scenario,["id","sha256"])||d.scenario.id!==s.id||d.scenario.sha256!==identity)throw Error("Incompatible timed experiment.");
 return validateTimed(s,d.config);
}
// Dispatch at the beginning of a period; arrival at start of period t+ceil(cost/step).
// Whole route capacity is reserved in the dispatch period only. In-flight consignments
// keep the dispatch-time path and arrival; subsequent closures affect new dispatches only.
// Stock dependency uses previous end stock (initial stock in period 1), before arrivals.
export function timedRun(s,config){return runTimed(s,config,false);}
// Freight accounting is an opt-in extension of the same timed dispatch engine.
export function freightRun(s,config){return runTimed(s,config,true);}
function runTimed(s,config,freight){
 const c=validateTimed(s,config),baseCaps=new Map(c.edge_caps.map(e=>[e.id,e.cap]));
 const typed=c.schema_version===2,compiled=typed?compileRestrictions(s,c.disruptions):[];
 const byId=new Map(s.edges.map(e=>[e.id,e]));
 function run(baseline){
  const stock=new Map(c.destinations.map(d=>[d.id,d.initial_stock])),queue=[],totals=new Map(c.destinations.map(d=>[d.id,{id:d.id,dispatched:0,arrived:0,served:0,unmet:0}]));
  const rows=[],waitingDispatch=new Map(c.destinations.map(d=>[d.id,0]));
  for(let period=1;period<=c.periods;period++){
   const dependencyBlocked=c.dependency!==null&&stock.get(c.dependency.destination_id)<c.dependency.minimum_stock;
   const costs=new Map(),caps=new Map(),states=[],directionCaps=new Map();
   for(const e of s.edges){
    if(typed&&!baseline){
     const state=effectiveEdge(e,baseCaps.get(e.id),compiled,period,dependencyBlocked&&c.dependency.edge_id===e.id);
     costs.set(e.id,{forward:state.forward.cost_min,reverse:state.reverse.cost_min});caps.set(e.id,state.limit);directionCaps.set(e.id,{forward:state.forward.cap,reverse:state.reverse.cap});states.push(state);continue;
    }
    const event=baseline?null:c.disruptions.find(x=>x.id===e.id&&period>=x.start&&period<x.end);
    const blocked=dependencyBlocked&&c.dependency.edge_id===e.id;
    const limit=blocked||event?.mode==="closed"?0:event?.mode==="limited"?Math.min(baseCaps.get(e.id),event.cap):baseCaps.get(e.id);
    const cost=e.baseline_cost_min+(event?.mode==="limited"?event.extra_min:0);
    if(limit>0)costs.set(e.id,cost);
    caps.set(e.id,limit);
    states.push({id:e.id,limit,cost_min:limit>0?cost:null,reason:blocked?"dependency":event?.mode??(limit===0?"zero-cap":"normal")});
   }
   const paths=typed&&!baseline?shortestPathsWithDirectionalCosts(s,costs):shortestPathsWithCosts(s,costs),arrivals=new Map(c.destinations.map(d=>[d.id,0]));
   for(const q of queue)if(q.arrival_period===period)arrivals.set(q.id,arrivals.get(q.id)+q.amount);
   let remaining=c.source_budget;
   const destinations=[];
   for(const d of c.destinations){
    const route=paths[d.id],eligible=route.cost_min!==null&&route.cost_min<=c.threshold_min,path=route.path_edge_ids??[];
    const directed=typed&&!baseline;
    function routeLegs(ids){
      let at=s.geography.origin;
      return ids.map(id=>{const e=byId.get(id),direction=e.from===at?"forward":"reverse";at=direction==="forward"?e.to:e.from;return {id,direction};});
    }
    const waiting_start=waitingDispatch.get(d.id),requested=freight?waiting_start+d.request:d.request;
    let amount=0,arrival_period=null;
    const dispatches=[];
    function dispatch(chosen,quantity){
      if(quantity<=0)return;
      const ids=chosen.path_edge_ids,legs=directed?routeLegs(ids):[];
      remaining-=quantity;
      for(const id of ids)caps.set(id,caps.get(id)-quantity);
      for(const l of legs)directionCaps.get(l.id)[l.direction]-=quantity;
      const arrival=period+Math.ceil(chosen.cost_min/c.period_minutes);
      const shipment={id:d.id,dispatch_period:period,arrival_period:arrival,amount:quantity,path_edge_ids:[...ids]};
      queue.push(shipment);amount+=quantity;
      if(freight)dispatches.push({...shipment,cost_min:chosen.cost_min});
      else arrival_period=arrival;
    }
    if(!freight){
      const legs=directed?routeLegs(path):[];
      const q=eligible?Math.min(requested,remaining,...path.map(id=>caps.get(id)),...legs.map(l=>directionCaps.get(l.id)[l.direction])):0;
      dispatch(route,q);
    }else{
      // Existing directional shortest-path solver, but only over residual capacity.
      // Each positive iteration clears the request/budget or saturates a shared or
      // directional edge, bounding work. Destination order remains explicit.
      for(let attempt=0;attempt<2*s.edges.length+1&&amount<requested&&remaining>0;attempt++){
        const residual=new Map();
        for(const e of s.edges){
          const shared=caps.get(e.id),cst=costs.get(e.id),dir=directionCaps.get(e.id);
          const f=directed?cst?.forward:cst,rev=directed?cst?.reverse:e.bidirectional?cst:null;
          residual.set(e.id,{forward:shared>0&&(!directed||dir.forward>0)?f??null:null,reverse:e.bidirectional&&shared>0&&(!directed||dir.reverse>0)?rev??null:null});
        }
        const chosen=shortestPathsWithDirectionalCosts(s,residual)[d.id];
        if(chosen.cost_min===null||chosen.cost_min>c.threshold_min)break;
        const ids=chosen.path_edge_ids,legs=directed?routeLegs(ids):[];
        const q=Math.min(requested-amount,remaining,...ids.map(id=>caps.get(id)),...legs.map(l=>directionCaps.get(l.id)[l.direction]));
        if(q<=0)break;
        dispatch(chosen,q);
      }
      waitingDispatch.set(d.id,requested-amount);
      if(dispatches.length&&dispatches.every(x=>x.arrival_period===dispatches[0].arrival_period))arrival_period=dispatches[0].arrival_period;
    }
    const start_stock=stock.get(d.id),arrived=arrivals.get(d.id),served=Math.min(start_stock+arrived,d.demand),unmet=d.demand-served,end_stock=start_stock+arrived-served;
    stock.set(d.id,end_stock);const t=totals.get(d.id);t.dispatched+=amount;t.arrived+=arrived;t.served+=served;t.unmet+=unmet;
    destinations.push({id:d.id,cost_min:route.cost_min,path_edge_ids:route.path_edge_ids,dispatched:amount,arrival_period,arrived,start_stock,served,unmet,end_stock,...(freight?{offered:d.request,waiting_start,waiting_dispatch:waitingDispatch.get(d.id),dispatches}:{})});
   }
   rows.push({period,source_budget:c.source_budget,unused_budget:remaining,dependency_blocked:dependencyBlocked,destinations,edges:states.map(e=>({...e,used:e.limit-caps.get(e.id),...(typed&&!baseline?{forward:{...e.forward,used:e.forward.cap-directionCaps.get(e.id).forward},reverse:{...e.reverse,used:e.reverse.cap-directionCaps.get(e.id).reverse}}:{})}))});
  }
  const pending=queue.filter(q=>q.arrival_period>c.periods),destinations=c.destinations.map(d=>({...totals.get(d.id),end_stock:stock.get(d.id),in_transit:pending.filter(q=>q.id===d.id).reduce((n,q)=>n+q.amount,0),...(freight?{offered:d.request*c.periods,waiting_dispatch:waitingDispatch.get(d.id)}:{})}));
  const sum=key=>destinations.reduce((n,d)=>n+d[key],0);
  if(freight&&destinations.some(d=>d.offered!==d.waiting_dispatch+d.dispatched||d.dispatched!==d.arrived+d.in_transit))throw Error("Freight conservation error");
  return {rows,destinations,pending,dispatched:sum("dispatched"),arrived:sum("arrived"),served:sum("served"),unmet:sum("unmet"),in_transit:sum("in_transit"),...(freight?{offered:sum("offered"),waiting_dispatch:sum("waiting_dispatch")}:{})};
 }
 return {baseline:run(true),intervention:run(false)};
}
export function sensitivity(s,config){
 const c=validateTimed(s,config),cases=[];
 const scale=(v,p)=>Math.min(10000,Math.floor(v*p/100));
 for(const budget_pct of [50,100,150])for(const demand_pct of [50,100,150]){
  const input={...c,source_budget:scale(c.source_budget,budget_pct),destinations:c.destinations.map(d=>({...d,demand:scale(d.demand,demand_pct)}))};
  const r=timedRun(s,input);
  cases.push({budget_pct,demand_pct,budget:input.source_budget,demand:input.destinations.reduce((n,d)=>n+d.demand,0),baseline_unmet:r.baseline.unmet,intervention_unmet:r.intervention.unmet,delta_unmet:r.intervention.unmet-r.baseline.unmet,in_transit:r.intervention.in_transit});
 }
 return {cases,min_delta:Math.min(...cases.map(x=>x.delta_unmet)),max_delta:Math.max(...cases.map(x=>x.delta_unmet))};
}
export function referenceChecks(s,receipt){
 const paths=shortestPathsWithCosts(s,new Map(s.edges.map(e=>[e.id,e.baseline_cost_min])));
 return receipt.comparisons.filter(x=>x.scenario===s.id).map(x=>{
  const model_min=paths[x.destination]?.cost_min??null;
  return {...x,model_min,within_reference:model_min!==null&&model_min>=x.lower_min&&model_min<=x.upper_min};
 });
}
