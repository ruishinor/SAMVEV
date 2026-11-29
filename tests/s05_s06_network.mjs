import assert from "node:assert/strict";
import {readFileSync,readdirSync} from "node:fs";
import {redundancy,allocate,allocationDefaults,validateAllocation,allocationDefinition,readAllocationDefinition} from "../web/js/ext/simulation/network-analysis.mjs";
const base=new URL("../web/js/ext/simulation/",import.meta.url);
const packets=readdirSync(base).filter(n=>/^s0[24].*\.json$/.test(n)).sort();
assert.equal(packets.length,7);
for(const path of packets){
 const s=JSON.parse(readFileSync(new URL(path,base),"utf8")),before=JSON.stringify(s),c=allocationDefaults(s);
 const report=redundancy(s,1440);assert.equal(report.failures.length,s.edges.length);assert.equal(report.perDestination.length,s.geography.destinations.length);
 for(const row of report.failures)for(const d of row.destinations)if(d.path_edge_ids)assert.ok(!d.path_edge_ids.includes(row.edge));
 const result=allocate(s,{...c,threshold_min:1440});
 assert.deepEqual(allocate(s,{...c,threshold_min:1440}),result);
 for(const run of [result.baseline,result.intervention]){
  for(const row of run.rows){assert.equal(row.allocations.reduce((a,d)=>a+d.delivered,0)+row.unused_budget,row.source_budget);for(const e of row.edges){assert.ok(e.used>=0&&e.used<=e.limit);assert.equal(e.used,row.allocations.filter(d=>d.path_edge_ids?.includes(e.id)).reduce((a,d)=>a+d.delivered,0));}
   for(const d of row.allocations){assert.equal(d.start_stock+d.delivered-d.served,d.end_stock);assert.ok(d.end_stock>=0&&d.delivered<=d.requested);if(!d.eligible)assert.equal(d.delivered,0);}
  }
  assert.equal(run.delivered,run.destinations.reduce((a,d)=>a+d.delivered,0));assert.equal(run.unmet,run.destinations.reduce((a,d)=>a+d.unmet,0));for(const d of run.destinations){const config=c.destinations.find(x=>x.id===d.id);assert.equal(config.initial_stock+d.delivered-d.served,d.end_stock);assert.equal(config.demand*c.periods-d.served,d.unmet);}
 }
 const hash="a".repeat(64);assert.deepEqual(readAllocationDefinition(s,hash,allocationDefinition(s,hash,c)),validateAllocation(s,c));
 assert.throws(()=>readAllocationDefinition(s,"b".repeat(64),allocationDefinition(s,hash,c)));
 for(const patch of [{source_budget:-1},{limited_edge_cap:10001},{periods:25},{destinations:[]},{edge_caps:[]},{extra:true}])assert.throws(()=>validateAllocation(s,{...c,...patch}));
 assert.equal(JSON.stringify(s),before);
}
const h=JSON.parse(readFileSync(new URL("s04-hirtshals-ferries.json",base),"utf8")),c={...allocationDefaults(h),threshold_min:1440,source_budget:15};
const a=allocate(h,c);
assert.deepEqual(a.baseline.rows[0].allocations.map(d=>d.delivered),[10,5]);
assert.deepEqual(a.intervention.rows[1].allocations.map(d=>d.delivered),[0,10]);
assert.deepEqual(allocate(h,{...c,destinations:[...c.destinations].reverse()}).baseline.rows[0].allocations.map(d=>[d.id,d.delivered]),[[c.destinations[1].id,10],[c.destinations[0].id,5]]);
const limited=allocate(h,{...c,intervention:"limited",limited_edge_cap:3});
assert.equal(limited.intervention.rows[1].allocations[0].delivered,3);
const cap=allocate(h,{...c,edge_caps:c.edge_caps.map(e=>({...e,cap:2}))});
assert.deepEqual(cap.baseline.rows[0].allocations.map(d=>d.delivered),[2,2]);
// Shared segment: Oslo–Geilo and Oslo–Bergen use the same first edge.
const rail=JSON.parse(readFileSync(new URL("s02a2-oslo-bergen-rail.json",base),"utf8")),rc={...allocationDefaults(rail),threshold_min:1440,source_budget:100,edge_caps:rail.edges.map(e=>({id:e.id,cap:12}))};
const rr=allocate(rail,rc).baseline.rows[0];assert.equal(rr.allocations.reduce((n,d)=>n+d.delivered,0),12);assert.equal(rr.edges.find(e=>e.id==="rail:oslo-geilo").used,12);
console.log("P2/P3: seven networks, deterministic failure matrix and capacity/stock conservation passed.");
