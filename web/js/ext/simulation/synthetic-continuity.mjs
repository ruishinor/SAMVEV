// Fictional, non-geographic teaching exercise. No real facility, stock or dependency.
import {timedRun} from "./timed-model.mjs";
import {assessServiceFunction,syntheticServiceExample} from "./service-function.mjs";
const fields=["version","initial_stock","offered","capacity","demand","threshold","closure_periods","limited_capacity"];
const int=(v,lo,hi)=>Number.isSafeInteger(v)&&v>=lo&&v<=hi;
export const continuityDefaults=()=>({version:1,initial_stock:20,offered:10,capacity:15,demand:10,threshold:8,closure_periods:3,limited_capacity:5});
function validate(c){
 if(!c||typeof c!=="object"||Array.isArray(c)||Object.keys(c).length!==fields.length||!fields.every(k=>Object.hasOwn(c,k))||c.version!==1||!["initial_stock","offered","capacity","demand","threshold","limited_capacity"].every(k=>int(c[k],0,1000))||!int(c.closure_periods,1,4)||c.limited_capacity>c.capacity)throw Error("Invalid fictional continuity assumptions.");
 return {...c};
}
function graph(){
 return {schema_version:1,model_kind:"bounded_simplified_connectivity",result_kind:"simulation",id:"synthetic:continuity-regional",geography:{origin:"fictional-source",destinations:["fictional-region"],bounds_xy:[0,0,3,3]},nodes:[{id:"fictional-source",name:"Fictional origin",municipality_id:"fictional",x:1,y:1},{id:"fictional-region",name:"Fictional region",municipality_id:"fictional",x:2,y:2}],edges:[{id:"fictional-transport",from:"fictional-source",to:"fictional-region",connection_type:"synthetic",baseline_cost_min:60,bidirectional:false}],event:{edge_id:"fictional-transport",limited_service_extra_min:0},metrics:{thresholds_min:[60]},initial_phase:"baseline",transitions:{baseline:{},closed:{},limited:{},restored:{}},actions:{}};
}
export function continuityRun(input){
 const c=validate(input),s=graph(),periods=8,limitedStart=2+c.closure_periods;
 const restrictions=[{id:"r1",target:{kind:"connection",id:"fictional-transport"},direction:"forward",start:2,end:limitedStart,restore:null,mode:"closed",extra_min:0,cap:0},{id:"r2",target:{kind:"connection",id:"fictional-transport"},direction:"forward",start:limitedStart,end:limitedStart+1,restore:null,mode:"limited",extra_min:0,cap:c.limited_capacity}];
 const t=timedRun(s,{schema_version:2,periods,period_minutes:60,threshold_min:60,source_budget:c.offered,destinations:[{id:"fictional-region",demand:c.demand,initial_stock:c.initial_stock,request:c.offered}],edge_caps:[{id:"fictional-transport",cap:c.capacity}],disruptions:restrictions,dependency:null});
 const fixture=syntheticServiceExample(),q=value=>({value,unit:fixture.unit,source_id:"fictional-assumptions"});
 const rows=t.baseline.rows.map((b,k)=>{
  const i=t.intervention.rows[k],normal=b.destinations[0],affected=i.destinations[0];
  // Defined fictional conversion: one consumed input token provides one abstract service unit.
  // Use the existing service-function threshold semantics for the same-period comparison.
  const assessed=assessServiceFunction({...fixture,threshold:q(c.threshold),demand:q(c.demand),baseline:q(normal.served),disruption:{provision:q(affected.served)},recovery:{provision:q(affected.served)}});
  return {period:b.period,transport_state:b.period===1||b.period>limitedStart?"normal":b.period===limitedStart?"limited":"unavailable",baseline:{dispatched:normal.dispatched,arrived:normal.arrived,end_stock:normal.end_stock,provision:normal.served,threshold_met:assessed.rows[0].threshold_met,unserved:assessed.rows[0].unserved},intervention:{dispatched:affected.dispatched,arrived:affected.arrived,end_stock:affected.end_stock,provision:affected.served,threshold_met:assessed.rows[1].threshold_met,unserved:assessed.rows[1].unserved}};
 });
 return {version:1,model:"fictional-regional-continuity/v1",scope:"fictional-region-a",unit:"abstract input tokens / service units (1:1 teaching assumption)",config:c,rows,baseline_unserved:t.baseline.unmet,intervention_unserved:t.intervention.unmet,baseline_in_transit:t.baseline.in_transit,intervention_in_transit:t.intervention.in_transit,provenance:fixture.provenance};
}
