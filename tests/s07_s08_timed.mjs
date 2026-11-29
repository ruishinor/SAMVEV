import assert from "node:assert/strict";
import {readFileSync,readdirSync} from "node:fs";
import "../web/js/ext/simulation/timed-ui.mjs";
import {timedDefaults,upgradeTimed,validateTimed,timedRun,freightRun,sensitivity,timedDefinition,readTimedDefinition,referenceChecks} from "../web/js/ext/simulation/timed-model.mjs";
import {shortestPaths,shortestPathsWithCosts,shortestPathsWithDirectionalCosts} from "../web/js/ext/simulation/reference.mjs";
import {targetCatalog} from "../web/js/ext/simulation/restrictions.mjs";
const base=new URL("../web/js/ext/simulation/",import.meta.url);
const read=n=>JSON.parse(readFileSync(new URL(n,base),"utf8")),receipt=read("reference-context.json");
const packets=readdirSync(base).filter(n=>/^s0[24].*\.json$/.test(n)).sort();assert.equal(packets.length,7);
for(const n of packets){
 const s=read(n),before=JSON.stringify(s),c=timedDefaults(s),r=timedRun(s,c);
 assert.deepEqual(shortestPathsWithCosts(s,new Map(s.edges.map(e=>[e.id,e.baseline_cost_min]))),shortestPaths(s,"baseline"));
 assert.equal(shortestPathsWithCosts(s,new Map())[s.geography.destinations[0]].cost_min,null);
 assert.deepEqual(timedRun(s,c),r);
 const migrated=upgradeTimed(s,c),m=timedRun(s,migrated);
 assert.deepEqual(m.baseline,r.baseline);
 assert.deepEqual(m.intervention.rows.map(row=>row.destinations),r.intervention.rows.map(row=>row.destinations));
 assert.deepEqual(m.intervention.pending,r.intervention.pending);
 assert.deepEqual(m.intervention.destinations,r.intervention.destinations);
 assert.deepEqual(readTimedDefinition(s,"a".repeat(64),timedDefinition(s,"a".repeat(64),migrated)),migrated);
 assert.equal(timedDefinition(s,"a".repeat(64),c).version,1);
 assert.equal(timedDefinition(s,"a".repeat(64),migrated).version,2);
 assert.deepEqual(timedRun(s,{...migrated,disruptions:[]}).intervention.rows.map(row=>row.destinations),r.baseline.rows.map(row=>row.destinations));
 assert.equal(targetCatalog(s).some(t=>t.kind==="service-area"),false);
 for(const run of [r.baseline,r.intervention]){
  assert.equal(run.dispatched,run.arrived+run.in_transit);
  for(const row of run.rows){
   assert.equal(row.destinations.reduce((n,d)=>n+d.dispatched,0)+row.unused_budget,row.source_budget);
   for(const e of row.edges){assert.ok(e.used>=0&&e.used<=e.limit);assert.equal(e.used,row.destinations.filter(d=>d.path_edge_ids?.includes(e.id)).reduce((n,d)=>n+d.dispatched,0));}
   for(const d of row.destinations){assert.equal(d.start_stock+d.arrived-d.served,d.end_stock);assert.ok(d.end_stock>=0);if(d.dispatched>0)assert.equal(d.arrival_period,row.period+Math.ceil(d.cost_min/c.period_minutes));}
  }
  for(const d of run.destinations){const input=c.destinations.find(x=>x.id===d.id);assert.equal(d.dispatched,d.arrived+d.in_transit);assert.equal(input.initial_stock+d.arrived-d.served,d.end_stock);assert.equal(input.demand*c.periods-d.served,d.unmet);}
 }
 const grid=sensitivity(s,c);assert.equal(grid.cases.length,9);assert.equal(grid.cases.find(x=>x.budget_pct===100&&x.demand_pct===100).intervention_unmet,r.intervention.unmet);
 assert.deepEqual(readTimedDefinition(s,"a".repeat(64),timedDefinition(s,"a".repeat(64),c)),validateTimed(s,c));
 assert.throws(()=>readTimedDefinition(s,"b".repeat(64),timedDefinition(s,"a".repeat(64),c)));
 for(const patch of [{periods:49},{period_minutes:0},{source_budget:-1},{disruptions:[{...c.disruptions[0],end:2}]},{disruptions:[c.disruptions[0],c.disruptions[0]]},{dependency:{edge_id:"bad",destination_id:s.geography.destinations[0],minimum_stock:1}},{extra:true}])assert.throws(()=>validateTimed(s,{...c,...patch}));
 assert.equal(JSON.stringify(s),before);
}
const h=read("s04-hirtshals-ferries.json"),c={...timedDefaults(h),period_minutes:240,source_budget:15};
let r=timedRun(h,c);assert.deepEqual(r.baseline.rows[0].destinations.map(d=>d.dispatched),[10,5]);assert.deepEqual(r.intervention.rows[1].destinations.map(d=>d.arrived),[10,5]);assert.deepEqual(r.intervention.rows[1].destinations.map(d=>d.dispatched),[0,10]);
const both={...c,disruptions:h.edges.map(e=>({id:e.id,start:1,end:3,mode:"closed",extra_min:0,cap:0}))};r=timedRun(h,both);assert.equal(r.intervention.rows[0].destinations.reduce((n,d)=>n+d.dispatched,0),0);
const limited={...c,disruptions:[{id:h.edges[0].id,start:1,end:2,mode:"limited",extra_min:60,cap:3}]};r=timedRun(h,limited);assert.equal(r.intervention.rows[0].destinations[0].dispatched,3);assert.equal(r.intervention.rows[0].destinations[0].arrival_period,3);
const dep={...c,dependency:{edge_id:h.edges[0].id,destination_id:h.geography.destinations[1],minimum_stock:21}};r=timedRun(h,dep);assert.ok(r.baseline.rows[0].dependency_blocked);assert.equal(r.baseline.rows[0].destinations[0].dispatched,0);
const berg=referenceChecks(read("s02a2-oslo-bergen-rail.json"),receipt);assert.equal(berg[0].model_min,390);assert.equal(berg[0].within_reference,true);
const stockholm=referenceChecks(read("s02a2-oslo-stockholm-rail.json"),receipt);assert.equal(stockholm[0].model_min,321);assert.equal(stockholm[0].within_reference,true);
console.log("P3–P6: 7 networks, deterministic timed dispatch, conservation, schedules, dependency and 9-case sensitivity checks passed.");

// Explicitly synthetic graph with a directional connection and unrelated alternative.
const a="synthetic:edge-a",b="synthetic:edge-b";
const synthetic={
 schema_version:1,model_kind:"bounded_simplified_connectivity",result_kind:"simulation",id:"synthetic:typed-overlap",
 geography:{origin:"origin",destinations:["alpha","beta"],bounds_xy:[0,0,10,10]},
 nodes:[{id:"origin",name:"Origin",kind:"synthetic",municipality_id:"synthetic",x:1,y:1},{id:"alpha",name:"Alpha",kind:"synthetic",municipality_id:"synthetic",x:2,y:2},{id:"beta",name:"Beta",kind:"synthetic",municipality_id:"synthetic",x:3,y:3}],
 edges:[{id:a,from:"origin",to:"alpha",connection_type:"synthetic",bidirectional:true,baseline_cost_min:60},{id:b,from:"origin",to:"beta",connection_type:"synthetic",bidirectional:true,baseline_cost_min:60}],
 event:{edge_id:a,limited_service_extra_min:60},
 metrics:{thresholds_min:[60,120]},initial_phase:"baseline",
 transitions:{baseline:{},closed:{},limited:{},restored:{}},actions:{}
};
synthetic.restriction_memberships=[
 {kind:"service",id:"synthetic-service",label:"Exercise service",edge_ids:[a]},
 {kind:"station-terminal",id:"synthetic-terminal",label:"Exercise terminal",edge_ids:[a]},
 {kind:"service-area",id:"synthetic-area",label:"Exercise area",edge_ids:[a,b]}
];
const seed={...upgradeTimed(synthetic,timedDefaults(synthetic)),source_budget:100};
const restriction=(id,kind,target,patch={})=>({id,target:{kind,id:target},direction:"both",start:1,end:5,restore:null,mode:"limited",extra_min:15,cap:8,...patch});
const x=restriction("r1","connection",a,{restore:3,extra_min:30,cap:6});
const y=restriction("r2","service","synthetic-service",{extra_min:45,cap:4});
const z=restriction("r3","station-terminal","synthetic-terminal",{direction:"forward",mode:"closed",extra_min:0,cap:0,start:2,end:4});
const config={...seed,disruptions:[x,y,z]};
const out=timedRun(synthetic,config);
const state=(p,id=a)=>out.intervention.rows[p-1].edges.find(e=>e.id===id);
assert.equal(state(1).forward.cost_min,135);
assert.equal(state(1).limit,4);
assert.equal(state(2).forward.cost_min,null);
assert.equal(state(2).reverse.cost_min,135);
assert.equal(state(2,b).reason,"normal");
assert.equal(state(3).reverse.cost_min,105);
assert.deepEqual(state(3).restriction_ids,["r2","r3"]);
assert.equal(state(4).forward.cost_min,105);
assert.equal(state(5).forward.cost_min,60);
assert.deepEqual(timedRun(synthetic,{...config,disruptions:[z,x,y]}),out);
assert.equal(out.intervention.rows[1].destinations[0].dispatched,0);
assert.ok(out.intervention.rows[1].destinations[1].dispatched>0);
const area=timedRun(synthetic,{...seed,disruptions:[restriction("r1","service-area","synthetic-area",{cap:0})]});
assert.ok(area.intervention.rows[0].edges.every(e=>e.limit===0));
assert.throws(()=>validateTimed(synthetic,{...seed,edge_caps:seed.edge_caps.slice(1)}));
assert.throws(()=>validateTimed(synthetic,{...seed,disruptions:[restriction("r1","service-area","unknown")]}));
assert.throws(()=>validateTimed(synthetic,{...seed,disruptions:[x,x]}));
assert.throws(()=>validateTimed(synthetic,{...seed,disruptions:Array.from({length:33},(_,i)=>({...x,id:"r"+(i+1)}))}));
assert.throws(()=>validateTimed(synthetic,{...seed,disruptions:[{...x,restore:1}]}));
assert.throws(()=>validateTimed(synthetic,{...seed,disruptions:[{...x,cap:10001}]}));
const forwardOnly=new Map([[a,{forward:60,reverse:null}]]);
assert.equal(shortestPathsWithDirectionalCosts(synthetic,forwardOnly,synthetic.edges[0].to)[synthetic.edges[0].from].cost_min,null);
assert.equal(shortestPathsWithDirectionalCosts(synthetic,forwardOnly,synthetic.edges[0].from)[synthetic.edges[0].to].cost_min,60);
const direct=timedRun(synthetic,{...seed,disruptions:[restriction("r1","connection",a,{mode:"closed",cap:0,extra_min:0})]});
assert.equal(direct.intervention.rows[0].destinations[0].dispatched,0);
assert.ok(direct.intervention.rows[0].destinations[1].dispatched>0);
const gate={...config,dependency:{edge_id:a,destination_id:synthetic.geography.destinations[1],minimum_stock:10000}};
assert.equal(timedRun(synthetic,gate).intervention.rows[0].edges.find(e=>e.id===a).reason,"dependency");
console.log("Typed restrictions: seven legacy migrations, synthetic scope, direction, composition and restoration passed.");

// Backlog extension preserves the legacy dispatch result and shares the typed engine.
const fs=read("s02a2-oslo-bergen-rail.json"), fc={...upgradeTimed(fs,timedDefaults(fs)),periods:7,period_minutes:420,source_budget:20,threshold_min:1440,dependency:null,destinations:fs.geography.destinations.map(id=>({id,demand:id==="station:bergen"?10:0,initial_stock:0,request:id==="station:bergen"?10:0})),edge_caps:fs.edges.map(e=>({id:e.id,cap:20})),disruptions:[{id:"r1",target:{kind:"connection",id:fs.event.edge_id},direction:"both",start:2,end:4,restore:null,mode:"closed",extra_min:0,cap:0}]};
const frozen=JSON.stringify([fs,fc]),legacy=timedRun(fs,fc),freight=freightRun(fs,fc);
const waiting=run=>run.rows.map(row=>row.destinations.reduce((n,x)=>n+x.waiting_dispatch,0));
assert.deepEqual(waiting(freight.baseline),[0,0,0,0,0,0,0]);
assert.deepEqual(waiting(freight.intervention),[0,10,20,10,0,0,0]);
assert.equal(freight.intervention.rows[3].destinations.find(x=>x.id==="station:bergen").dispatched,20);
assert.deepEqual(timedRun(fs,fc),legacy);assert.deepEqual(freightRun(fs,fc),freight);assert.equal(JSON.stringify([fs,fc]),frozen);
const partial=freightRun(fs,{...fc,disruptions:[...fc.disruptions,{...fc.disruptions[0],id:"r2",start:4,end:5,mode:"limited",extra_min:60,cap:5}]});
assert.deepEqual(waiting(partial.intervention),[0,10,20,25,15,5,0]);
const zeroFreight=freightRun(fs,{...fc,edge_caps:fc.edge_caps.map(x=>({...x,cap:0}))});
assert.equal(zeroFreight.intervention.waiting_dispatch,70);assert.equal(zeroFreight.intervention.dispatched,0);
for(const result of [freight,partial,zeroFreight])for(const run of [result.baseline,result.intervention]){
 assert.equal(run.offered,run.waiting_dispatch+run.in_transit+run.arrived);
 for(const row of run.rows)for(const x of row.destinations){assert.equal(x.waiting_start+x.offered-x.dispatched,x.waiting_dispatch);assert.equal(x.start_stock+x.arrived-x.served,x.end_stock);assert.ok(x.waiting_dispatch>=0);}
}
console.log("Freight backlog: reopening, limited restoration, zero capacity, conservation and unchanged timed behavior passed.");

// Independent fictional parallel paths: capacity exhaustion must not strand
// freight when another explicitly represented route is eligible.
const fg={...synthetic,id:"synthetic:freight-alternatives",geography:{...synthetic.geography,destinations:["alpha"]},edges:[{id:"fast",from:"origin",to:"alpha",connection_type:"rail",bidirectional:false,baseline_cost_min:60},{id:"alternate",from:"origin",to:"alpha",connection_type:"road",bidirectional:false,baseline_cost_min:120}],event:{edge_id:"fast",limited_service_extra_min:0},restriction_memberships:[]};
const altConfig={schema_version:2,periods:3,period_minutes:60,threshold_min:120,source_budget:10,destinations:[{id:"alpha",demand:10,initial_stock:0,request:10}],edge_caps:[{id:"fast",cap:4},{id:"alternate",cap:8}],disruptions:[{id:"r1",target:{kind:"connection",id:"fast"},direction:"forward",start:2,end:3,restore:null,mode:"closed",extra_min:0,cap:0}],dependency:null};
const ar=freightRun(fg,altConfig);
assert.deepEqual(ar.baseline.rows[0].destinations[0].dispatches.map(q=>[q.amount,q.arrival_period,q.path_edge_ids]),[[4,2,["fast"]],[6,3,["alternate"]]]);
assert.equal(ar.baseline.rows[0].destinations[0].arrival_period,null);
assert.equal(ar.intervention.rows[1].destinations[0].dispatched,8);
assert.equal(ar.intervention.rows[1].destinations[0].waiting_dispatch,2);
assert.deepEqual(ar.intervention.rows[1].destinations[0].dispatches.map(q=>q.path_edge_ids),[["alternate"]]);
assert.equal(ar.intervention.offered,ar.intervention.waiting_dispatch+ar.intervention.arrived+ar.intervention.in_transit);
for(const run of [ar.baseline,ar.intervention])for(const row of run.rows)for(const edge of row.edges)assert.equal(edge.used,row.destinations.flatMap(d=>d.dispatches).filter(q=>q.path_edge_ids.includes(edge.id)).reduce((n,q)=>n+q.amount,0));
assert.equal(timedRun(fg,altConfig).baseline.rows[0].destinations[0].dispatched,4);
assert.deepEqual(freightRun(fg,altConfig),ar);
