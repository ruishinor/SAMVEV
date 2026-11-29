import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {passengerRun,validatePassenger,passengerSensitivity,passengerDefinition,readPassengerDefinition} from "../web/js/ext/simulation/passenger-model.mjs";
const synthetic={schema_version:1,model_kind:"bounded_simplified_connectivity",result_kind:"simulation",id:"synthetic:passenger-pilot",geography:{origin:"o",destinations:["d"],bounds_xy:[0,0,10,10]},nodes:["o","x","d"].map((id,i)=>({id,name:id,municipality_id:"synthetic",x:i+1,y:i+1})),edges:[{id:"air",from:"o",to:"d",connection_type:"flight",bidirectional:true,baseline_cost_min:60},{id:"rail-a",from:"o",to:"x",connection_type:"rail",bidirectional:true,baseline_cost_min:60},{id:"rail-b",from:"x",to:"d",connection_type:"rail",bidirectional:true,baseline_cost_min:60}],event:{edge_id:"air",limited_service_extra_min:60},metrics:{thresholds_min:[60,120]},initial_phase:"baseline",transitions:{baseline:{},closed:{},limited:{},restored:{}},actions:{}};
const cfg={version:1,destination:"d",periods:4,period_minutes:60,threshold_min:120,demand:10,alternative_pct:50,max_wait_periods:2,edge_caps:[{id:"air",cap:10,occupied_forward:0,occupied_reverse:0},{id:"rail-a",cap:6,occupied_forward:1,occupied_reverse:1},{id:"rail-b",cap:4,occupied_forward:0,occupied_reverse:0}],disruptions:[{id:"r1",target:{kind:"connection",id:"air"},direction:"forward",start:1,end:3,restore:null,mode:"closed",extra_min:0,cap:0}]};
const before=JSON.stringify([synthetic,cfg]),r=passengerRun(synthetic,cfg);
assert.deepEqual(r,passengerRun(synthetic,cfg));
assert.equal(JSON.stringify([synthetic,cfg]),before);
assert.equal(r.baseline.completed,30);assert.equal(r.baseline.in_transit,10);
assert.equal(r.intervention.rows[0].alternative,4);
assert.equal(r.intervention.rows[0].waiting,6);
assert.equal(r.intervention.rows[1].alternative,4);
assert.equal(r.intervention.rows[1].cancelled,5);
assert.equal(r.intervention.rows[2].arrived,4);
assert.equal(r.intervention.rows[2].dispatched,14); // restored primary + residual alternative
for(const v of [r.baseline,r.intervention]){
 assert.equal(v.generated,v.completed+v.in_transit+v.waiting+v.cancelled);
 assert.equal(v.dispatched,v.completed+v.in_transit);
 for(const row of v.rows){
  assert.equal(row.period*cfg.demand,v.rows.slice(0,row.period).reduce((n,x)=>n+x.arrived+x.cancelled,0)+row.in_transit+row.waiting);
  for(const e of row.edges){assert.equal(e.limit,e.background+e.used+e.remaining);assert.ok(e.remaining>=0);assert.equal(e.used,row.trips.filter(t=>t.path_edge_ids.includes(e.id)).reduce((n,t)=>n+t.amount,0));}
 }
}
const none=passengerRun(synthetic,{...cfg,alternative_pct:0});assert.equal(none.intervention.alternative,0);
const zero=passengerRun(synthetic,{...cfg,demand:0});assert.equal(zero.intervention.generated,0);
const blocked=passengerRun(synthetic,{...cfg,edge_caps:cfg.edge_caps.map(e=>({...e,cap:0,occupied_forward:0,occupied_reverse:0}))});assert.equal(blocked.intervention.dispatched,0);assert.equal(blocked.intervention.cancelled,30);assert.equal(blocked.intervention.waiting,10);
const noDisruption=passengerRun(synthetic,{...cfg,disruptions:[]});assert.deepEqual(noDisruption.baseline,noDisruption.intervention);
const early=passengerRun(synthetic,{...cfg,disruptions:[{...cfg.disruptions[0],restore:2}]});assert.ok(early.intervention.rows[1].dispatched>=10);
const limited=passengerRun(synthetic,{...cfg,disruptions:[{...cfg.disruptions[0],mode:"limited",cap:3,extra_min:30}]});assert.equal(limited.intervention.rows[0].trips[0].amount,3);assert.equal(limited.intervention.rows[0].trips[0].cost_min,90);
for(const patch of [{demand:-1},{periods:49},{alternative_pct:101},{destination:"other"},{edge_caps:cfg.edge_caps.slice(1)},{edge_caps:cfg.edge_caps.map(e=>({...e,occupied_reverse:100}))}])assert.throws(()=>validatePassenger(synthetic,{...cfg,...patch}));
const actual=JSON.parse(readFileSync(new URL("../web/js/ext/simulation/s02a2-oslo-stockholm-rail.json",import.meta.url),"utf8")),raw=JSON.stringify(actual);
const realCfg={...cfg,destination:"station:stockholm-c",threshold_min:1440,edge_caps:actual.edges.map(e=>({id:e.id,cap:20,occupied_forward:0,occupied_reverse:0})),disruptions:[{...cfg.disruptions[0],target:{kind:"connection",id:actual.event.edge_id}}]};
const rail=passengerRun(actual,realCfg);assert.equal(rail.intervention.alternative,0);assert.equal(rail.intervention.rows[0].dispatched,0);assert.equal(JSON.stringify(actual),raw);
console.log("Passenger model: competing capacity, directional disruption, transfer-free journey accounting, waiting, cancellation and conservation passed.");
const cases=passengerSensitivity(synthetic,cfg);assert.equal(cases.length,9);const center=cases.find(x=>x.demand_pct===100&&x.capacity_pct===100);assert.equal(center.baseline_completed,r.baseline.completed);assert.equal(center.intervention_completed,r.intervention.completed);assert.equal(center.waiting,r.intervention.waiting);assert.deepEqual(passengerSensitivity(synthetic,cfg),cases);assert.equal(JSON.stringify([synthetic,cfg]),before);
for(const c of cases)assert.equal(c.demand*cfg.periods,c.intervention_completed+c.waiting+c.cancelled+c.in_transit);

const identity="a".repeat(64),definition=passengerDefinition(synthetic,identity,cfg);
assert.deepEqual(readPassengerDefinition(synthetic,identity,JSON.parse(JSON.stringify(definition))),validatePassenger(synthetic,cfg));
assert.deepEqual(passengerRun(synthetic,readPassengerDefinition(synthetic,identity,definition)),r);
for(const invalid of [{...definition,version:2},{...definition,model:"bounded-timed-dispatch/v2"},{...definition,scenario:{...definition.scenario,sha256:"b".repeat(64)}},{...definition,scenario:{...definition.scenario,id:"wrong"}},{...definition,config:{...cfg,demand:-1}},{...definition,extra:1}])assert.throws(()=>readPassengerDefinition(synthetic,identity,invalid));
assert.throws(()=>passengerDefinition(synthetic,["a".repeat(64)],cfg));

import {passengerCrosswalk,flightId} from "../web/js/ext/simulation/passenger-crosswalk.mjs";
const multi=passengerCrosswalk(actual);assert.equal(JSON.stringify(actual),raw);assert.equal(multi.edges.length,7);assert.equal(multi.nodes.length,7);assert.equal(multi.edges.filter(e=>e.connection_type==="transfer").length,2);assert.ok(multi.edges.filter(e=>e.id.startsWith("passenger:")).every(e=>!e.bidirectional));
const multiConfig={...realCfg,alternative_pct:100,periods:8,edge_caps:multi.edges.map(e=>({id:e.id,cap:20,occupied_forward:0,occupied_reverse:0})),disruptions:[{...cfg.disruptions[0],target:{kind:"connection",id:flightId}}]};
const mr=passengerRun(multi,multiConfig);assert.equal(mr.normal_path.cost_min,217);assert.equal(mr.intervention.rows[0].alternative,10);assert.equal(mr.intervention.rows[0].trips[0].cost_min,321);assert.equal(mr.intervention.rows[0].trips[0].path_edge_ids.length,2);assert.equal(mr.baseline.rows[0].trips[0].path_edge_ids.length,5);assert.equal(mr.baseline.rows[0].dispatched,10);assert.equal(mr.intervention.generated,mr.intervention.completed+mr.intervention.in_transit+mr.intervention.waiting+mr.intervention.cancelled);assert.deepEqual(mr,passengerRun(multi,multiConfig));assert.throws(()=>readPassengerDefinition(multi,"b".repeat(64),passengerDefinition(actual,identity,realCfg)));
