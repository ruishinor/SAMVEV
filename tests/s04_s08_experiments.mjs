import "../web/js/ext/simulation/experiment-ui.mjs";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {defaults,experiment,compare,validateConfig,definition,readDefinition,sourceRecord,edgeSources} from "../web/js/ext/simulation/experiments.mjs";
const base=new URL("../web/js/ext/simulation/",import.meta.url);
const ids=["s02a-bornholm-ferry-closure","s02a2-oslo-tromso-flight","s02a2-oslo-bergen-rail","s02a2-oslo-stockholm-rail"],expected=[null,235,null,null];
for(const [index,id] of ids.entries()){
 const s=JSON.parse(readFileSync(new URL(id+".json",base),"utf8")),before=JSON.stringify(s);
 const c={...defaults(s),threshold_min:1440},result=experiment(s,c);
 assert.equal(result.comparison.closed.cost_min,expected[index]);
 assert.equal(result.baseline.unmet,0);
 assert.equal(result.intervention.unmet,index===1?0:20);
 assert.equal(result.intervention.delivered,index===1?80:40);
 for(const run of [result.baseline,result.intervention]){
  assert.equal(c.initial_stock+run.delivered-run.served,run.end_stock);
  assert.equal(c.demand*c.periods-run.served,run.unmet);
  for(const row of run.rows){assert.equal(row.start_stock+row.delivered-row.served,row.end_stock);assert.ok(row.end_stock>=0);}
 }
 assert.deepEqual(experiment(s,c),result);
 assert.equal(compare(s,{...c,limited_extra_min:0}).limited.cost_min,result.comparison.baseline.cost_min);
 const strict=experiment(s,{...c,threshold_min:1});assert.equal(strict.baseline.delivered,0);assert.equal(strict.baseline.unmet,60);
 const identity="a".repeat(64);assert.deepEqual(readDefinition(s,identity,definition(s,identity,c)),c);
 assert.throws(()=>readDefinition(s,"b".repeat(64),definition(s,identity,c)));
 for(const patch of [{periods:25},{threshold_min:0},{demand:-1},{dispatch:1.5},{restoration_period:2},{destination:"missing"},{extra:true}])assert.throws(()=>validateConfig(s,{...c,...patch}));
 for(const n of s.nodes){const ref=sourceRecord(s,n);assert.equal(ref.municipality,n.municipality_id);if(n.kind==="station")assert.match(ref.url,/^https:/);}
 for(const e of s.edges){const refs=edgeSources(s,e);assert.ok(refs.length);for(const ref of refs)if(ref.kind==="documented-service-reference")assert.match(ref.url,/^https:/);}
 assert.equal(JSON.stringify(s),before);
}
console.log("Passed S04–S08 experimental model checks across four scenarios.");
