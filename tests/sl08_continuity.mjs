import assert from "node:assert/strict";
import {continuityDefaults,continuityRun} from "../web/js/ext/simulation/synthetic-continuity.mjs";
const c=continuityDefaults(),before=JSON.stringify(c),r=continuityRun(c);
assert.deepEqual(r,continuityRun(c));assert.equal(JSON.stringify(c),before);
assert.deepEqual(r.rows.map(x=>x.intervention.provision),[10,10,10,0,0,5,10,10]);
assert.deepEqual(r.rows.map(x=>x.intervention.threshold_met),[true,true,true,false,false,false,true,true]);
assert.equal(r.baseline_unserved,0);assert.equal(r.intervention_unserved,25);
assert.deepEqual(r.rows.map(x=>x.transport_state),["normal","unavailable","unavailable","unavailable","limited","normal","normal","normal"]);
for(const k of ["baseline","intervention"]){let stock=c.initial_stock;for(const row of r.rows){const x=row[k];assert.equal(x.end_stock,stock+x.arrived-x.provision);assert.equal(x.unserved,c.demand-x.provision);stock=x.end_stock;}}
const zero=continuityRun({...c,initial_stock:0,capacity:0,limited_capacity:0});assert.equal(zero.intervention_unserved,80);assert.ok(zero.rows.every(x=>x.intervention.provision===0));
const high=continuityRun({...c,initial_stock:1000});assert.equal(high.intervention_unserved,0);
for(const patch of [{closure_periods:0},{limited_capacity:16},{threshold:null},{initial_stock:-1},{scope:"real"},{offered:1001}])assert.throws(()=>continuityRun({...c,...patch}));
console.log("Fictional regional continuity: timed stock conservation, threshold and recovery separation passed.");
