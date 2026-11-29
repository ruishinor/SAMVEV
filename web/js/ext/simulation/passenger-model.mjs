// A bounded passenger accounting extension using the existing graph and restrictions.
// No timetables, observed occupancy, individual agents or new graph topology.
import {validate,shortestPathsWithCosts,shortestPathsWithDirectionalCosts} from "./reference.mjs";
import {validateRestrictions,compileRestrictions,effectiveEdge} from "./restrictions.mjs";
const int=(v,lo,hi)=>Number.isSafeInteger(v)&&v>=lo&&v<=hi;
const exact=(v,keys)=>v!==null&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
const fail=m=>{throw Error("Passenger assumptions: "+m);};
export function validatePassenger(s,c){
 validate(s);
 if(s.nodes.length>64||s.edges.length>128)fail("network exceeds bounded pilot");
 if(!exact(c,["version","destination","periods","period_minutes","threshold_min","demand","alternative_pct","max_wait_periods","edge_caps","disruptions"])||c.version!==1||!s.geography.destinations.includes(c.destination)||!int(c.periods,1,48)||!int(c.period_minutes,15,1440)||!int(c.threshold_min,1,2880)||!int(c.demand,0,10000)||!int(c.alternative_pct,0,100)||!int(c.max_wait_periods,1,48))fail("invalid destination, horizon, demand, choice or patience");
 if(!Array.isArray(c.edge_caps)||c.edge_caps.length!==s.edges.length||new Set(c.edge_caps.map(e=>e?.id)).size!==s.edges.length)fail("one capacity per edge required");
 for(const x of c.edge_caps){
  const e=s.edges.find(e=>e.id===x?.id);
  if(!e||!exact(x,["id","cap","occupied_forward","occupied_reverse"])||!int(x.cap,0,10000)||!int(x.occupied_forward,0,x.cap)||!int(x.occupied_reverse,0,x.cap)||x.occupied_forward+x.occupied_reverse>x.cap||(!e.bidirectional&&x.occupied_reverse!==0))fail("invalid shared capacity or competing occupancy");
 }
 return {...c,edge_caps:c.edge_caps.map(x=>({...x})).sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0),disruptions:validateRestrictions(s,c.disruptions,c.periods)};
}
export function passengerRun(s,input){
 const c=validatePassenger(s,input),byId=new Map(s.edges.map(e=>[e.id,e])),caps=new Map(c.edge_caps.map(e=>[e.id,e]));
 const normal=shortestPathsWithCosts(s,new Map(s.edges.map(e=>[e.id,e.baseline_cost_min])))[c.destination];
 if(normal.cost_min===null)fail("no baseline path in selected network");
 const compiled=compileRestrictions(s,c.disruptions);
 function legs(path){let at=s.geography.origin;return path.map(id=>{const e=byId.get(id),direction=e.from===at?"forward":"reverse";at=direction==="forward"?e.to:e.from;return {id,direction};});}
 const primary=legs(normal.path_edge_ids),samePath=path=>JSON.stringify(path)===JSON.stringify(normal.path_edge_ids);
 function run(baseline){
  const queue=[],pending=[],rows=[];let generated=0,completed=0,cancelled=0,dispatched=0,alternative=0,extraMinutes=0,waitingMinutes=0;
  for(let p=1;p<=c.periods;p++){
   const arriving=pending.filter(q=>q.arrival_period===p).reduce((n,q)=>n+q.amount,0);completed+=arriving;
   const willing=Math.floor(c.demand*c.alternative_pct/100);queue.push({start:p,willing,unwilling:c.demand-willing});generated+=c.demand;
   const edgeStates=new Map();
   for(const e of s.edges){
    const assumed=caps.get(e.id),eff=effectiveEdge(e,assumed.cap,baseline?[]:compiled,p,false);
    // Other passengers get priority. Directional and shared caps both apply.
    const f=Math.min(assumed.occupied_forward,eff.forward.cap,eff.limit);
    const rev=Math.min(assumed.occupied_reverse,eff.reverse.cap,eff.limit-f);
    edgeStates.set(e.id,{limit:eff.limit,remaining:eff.limit-f-rev,forward:eff.forward.cap-f,reverse:eff.reverse.cap-rev,costs:{forward:eff.forward.cost_min,reverse:eff.reverse.cost_min},background:f+rev,background_unserved:assumed.occupied_forward+assumed.occupied_reverse-f-rev,used:0});
   }
   const capacity=route=>Math.min(...route.map(l=>Math.min(edgeStates.get(l.id).remaining,edgeStates.get(l.id)[l.direction])));
   const cost=route=>route.some(l=>edgeStates.get(l.id).costs[l.direction]===null)?null:route.reduce((n,l)=>n+edgeStates.get(l.id).costs[l.direction],0);
   const count=alt=>queue.reduce((n,q)=>n+q.willing+(alt?0:q.unwilling),0);
   const trips=[];
   function allocate(route,path,costMin,alt){
    const amount=Math.min(count(alt),capacity(route));
    if(!int(amount,1,480000))return 0;
    let remaining=amount;
    for(const q of queue){for(const k of alt?["willing"]:["unwilling","willing"]){const take=Math.min(remaining,q[k]);q[k]-=take;remaining-=take;waitingMinutes+=take*(p-q.start)*c.period_minutes;}}
    if(remaining!==0)throw Error("Passenger conservation error");
    for(const l of route){const e=edgeStates.get(l.id);e.remaining-=amount;e[l.direction]-=amount;e.used+=amount;}
    const arrival_period=p+Math.ceil(costMin/c.period_minutes);
    const modes=[...new Set(path.map(id=>byId.get(id).connection_type).filter(x=>x!=="transfer"))];
    const trip={amount,dispatch_period:p,arrival_period,cost_min:costMin,path_edge_ids:[...path],modes,alternative:alt};
    pending.push(trip);trips.push(trip);dispatched+=amount;if(alt)alternative+=amount;
    extraMinutes+=amount*Math.max(0,costMin-normal.cost_min);
    return amount;
   }
   const primaryCost=cost(primary);
   if(primaryCost!==null&&primaryCost<=c.threshold_min)allocate(primary,normal.path_edge_ids,primaryCost,false);
   // Residual-path assignment reuses the existing directional solver. Each iteration
   // either clears willing demand or exhausts at least one directional/shared edge.
   for(let i=0;i<2*s.edges.length+1&&count(true)>0;i++){
    const costs=new Map([...edgeStates].map(([id,e])=>[id,{forward:e.remaining>0&&e.forward>0?e.costs.forward:null,reverse:e.remaining>0&&e.reverse>0?e.costs.reverse:null}]));
    const best=shortestPathsWithDirectionalCosts(s,costs)[c.destination];
    if(best.cost_min===null||best.cost_min>c.threshold_min||samePath(best.path_edge_ids))break;
    if(!allocate(legs(best.path_edge_ids),best.path_edge_ids,best.cost_min,true))break;
   }
   let expired=0;
   for(const q of queue)if(p-q.start+1>=c.max_wait_periods){expired+=q.willing+q.unwilling;q.willing=q.unwilling=0;}
   cancelled+=expired;
   const waiting=count(false),inTransit=dispatched-completed;
   if(generated!==completed+inTransit+waiting+cancelled)throw Error("Passenger conservation error");
   const edges=[...edgeStates].map(([id,e])=>({id,limit:e.limit,background:e.background,background_unserved:e.background_unserved,used:e.used,remaining:e.remaining}));
   rows.push({period:p,new_demand:c.demand,arrived:arriving,dispatched:trips.reduce((n,q)=>n+q.amount,0),alternative:trips.filter(q=>q.alternative).reduce((n,q)=>n+q.amount,0),cancelled:expired,waiting,in_transit:inTransit,trips,edges});
  }
  return {rows,generated,completed,dispatched,alternative,cancelled,waiting:rows.at(-1).waiting,in_transit:dispatched-completed,additional_travel_passenger_minutes:extraMinutes,waiting_passenger_minutes_before_dispatch:waitingMinutes};
 }
 return {model:"bounded-passenger/v1",config:c,normal_path:normal,baseline:run(true),intervention:run(false)};
}

/** Deterministic sensitivity, not probabilities: keep competing occupancy fixed.
 * Nominal capacities cannot fall below the explicitly reserved normal occupancy.
 * Typed intervention caps and windows are unchanged across cases.
 */
export function passengerSensitivity(s,input){
 const c=validatePassenger(s,input),cases=[];
 for(const demand_pct of [50,100,150])for(const capacity_pct of [50,100,150]){
  const cfg={...c,demand:Math.min(10000,Math.floor(c.demand*demand_pct/100)),edge_caps:c.edge_caps.map(e=>({...e,cap:Math.max(e.occupied_forward+e.occupied_reverse,Math.min(10000,Math.floor(e.cap*capacity_pct/100)))}))};
  const r=passengerRun(s,cfg),b=r.baseline,i=r.intervention;
  cases.push({demand_pct,capacity_pct,demand:cfg.demand,edge_caps:cfg.edge_caps.map(e=>({id:e.id,cap:e.cap})),baseline_completed:b.completed,intervention_completed:i.completed,completion_change:i.completed-b.completed,waiting:i.waiting,cancelled:i.cancelled,in_transit:i.in_transit});
 }
 return cases;
}

/** Portable assumptions are bound to the exact scenario packet, not to session commands. */
export function passengerDefinition(s,identity,c){
 if(typeof identity!=="string"||!(/^[a-f0-9]{64}$/).test(identity))fail("invalid scenario identity");
 return {version:1,model:"bounded-passenger/v1",scenario:{id:s.id,sha256:identity},config:validatePassenger(s,c)};
}
export function readPassengerDefinition(s,identity,d){
 if(!exact(d,["version","model","scenario","config"])||d.version!==1||d.model!=="bounded-passenger/v1"||!exact(d.scenario,["id","sha256"])||d.scenario.id!==s.id||d.scenario.sha256!==identity)fail("incompatible passenger definition");
 return passengerDefinition(s,identity,d.config).config;
}
