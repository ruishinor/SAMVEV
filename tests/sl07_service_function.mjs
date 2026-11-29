import assert from "node:assert/strict";
import {validateServiceFunction,assessServiceFunction,syntheticServiceExample} from "../web/js/ext/simulation/service-function.mjs";
const f=syntheticServiceExample(),before=JSON.stringify(f),result=assessServiceFunction(f);
assert.deepEqual(result.rows.map(r=>[r.threshold_met,r.unserved,r.demand_coverage]),[[true,0,1],[false,60,.4],[true,20,.8]]);
assert.equal(JSON.stringify(f),before);
assert.deepEqual(assessServiceFunction(f),result);
const zero=syntheticServiceExample();zero.disruption.provision.value=0;
assert.equal(assessServiceFunction(zero).rows[1].unserved,100);
const unknown=syntheticServiceExample();unknown.provenance.push({id:"missing",kind:"unavailable",source:"Not available",date:"2026-11-29",coverage:"Fictional region",rights:"No data",limitation:"No value"});
unknown.disruption.provision={value:null,unit:unknown.unit,source_id:"missing"};
assert.deepEqual(assessServiceFunction(unknown).rows[1],{phase:"disruption",provision:null,threshold_met:null,unserved:null,demand_coverage:null});
const noDemand=syntheticServiceExample();noDemand.demand.value=0;
assert.equal(assessServiceFunction(noDemand).rows[1].demand_coverage,null);
for(const mutate of [
 x=>x.unit="MW",x=>x.demand.unit="passenger-trips/period",x=>x.baseline.source_id="no-source",
 x=>x.baseline.source_id="dsb-kiks",x=>x.threshold.value=null,x=>x.baseline.value=-1,
 x=>x.baseline.value=Infinity,x=>x.scope.kind="real-facility",x=>x.scope.id="oslo",x=>x.scope.id=["fictional-region-a"],
 x=>x.provenance[0].date="2026-02-30",x=>x.provenance[0].rights="",x=>x.provenance.push(x.provenance[0]),
 x=>x.scope.coordinates=[0,0],x=>x.version=2
]){const x=syntheticServiceExample();mutate(x);assert.throws(()=>validateServiceFunction(x));}
