import assert from "node:assert/strict";
import {readFileSync,readdirSync} from "node:fs";
import "../web/js/ext/simulation/timed-ui.mjs";
import {timedDefaults,validateTimed,timedRun,sensitivity,timedDefinition,readTimedDefinition,referenceChecks} from "../web/js/ext/simulation/timed-model.mjs";
import {shortestPaths,shortestPathsWithCosts} from "../web/js/ext/simulation/reference.mjs";
const base=new URL("../web/js/ext/simulation/",import.meta.url);
const read=n=>JSON.parse(readFileSync(new URL(n,base),"utf8")),receipt=read("reference-context.json");
const packets=readdirSync(base).filter(n=>/^s0[24].*\.json$/.test(n)).sort();assert.equal(packets.length,7);
for(const n of packets){
 const s=read(n),before=JSON.stringify(s),c=timedDefaults(s),r=timedRun(s,c);
 assert.deepEqual(shortestPathsWithCosts(s,new Map(s.edges.map(e=>[e.id,e.baseline_cost_min]))),shortestPaths(s,"baseline"));
 assert.equal(shortestPathsWithCosts(s,new Map())[s.geography.destinations[0]].cost_min,null);
 assert.deepEqual(timedRun(s,c),r);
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
