// Public, bounded service-function contract; no actual dependency inference.
const exact=(v,keys)=>v!==null&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).length===keys.length&&keys.every(k=>Object.hasOwn(v,k));
const integer=(v,min,max)=>Number.isSafeInteger(v)&&v>=min&&v<=max;
const str=(v,max=240)=>typeof v==="string"&&v.trim().length>0&&v.length<=max;
const id=v=>typeof v==="string"&&/^[a-z][a-z0-9-]{0,63}$/.test(v);
const date=v=>typeof v==="string"&&/^\d{4}-\d{2}-\d{2}$/.test(v)&&Number.isFinite(Date.parse(v))&&new Date(v).toISOString().slice(0,10)===v;
const units=["service-units/period","passenger-trips/period"];
const kinds=["documented","inferred","scenario-assumption","unavailable"];
const fail=m=>{throw Error("Service function: "+m);};

export function validateServiceFunction(v){
 if(!exact(v,["version","id","function","scope","unit","period_minutes","threshold","baseline","demand","disruption","recovery","provenance"])||v.version!==1||!id(v.id)||!["transport","supply-continuity"].includes(v.function)||!units.includes(v.unit)||!integer(v.period_minutes,15,1440))fail("invalid contract, function, unit or period");
 // V1 deliberately accepts only fictional regions. Real aggregate context may be cited separately;
 // admission to the public model is a publication decision, not a self-asserted JSON flag.
 if(!exact(v.scope,["kind","id","population"])||v.scope.kind!=="synthetic-region"||typeof v.scope.id!=="string"||!/^fictional-[a-z0-9-]{1,48}$/.test(v.scope.id)||!(v.scope.population===null||integer(v.scope.population,1,10000000)))fail("invalid or non-fictional scope");
 if(!Array.isArray(v.provenance)||v.provenance.length<1||v.provenance.length>16)fail("missing provenance");
 const refs=new Map();
 for(const p of v.provenance){
  if(!exact(p,["id","kind","source","date","coverage","rights","limitation"])||!id(p.id)||refs.has(p.id)||!kinds.includes(p.kind)||!str(p.source)||!date(p.date)||!str(p.coverage)||!str(p.rights)||!str(p.limitation))fail("invalid provenance");
  refs.set(p.id,p);
 }
 function quantity(q){
  if(!exact(q,["value","unit","source_id"])||q.unit!==v.unit||!refs.has(q.source_id))fail("invalid quantity or missing provenance");
  const kind=refs.get(q.source_id).kind;
  if(q.value===null){if(kind!=="unavailable")fail("unknown value must be marked unavailable");}
  else if(!integer(q.value,0,10000000)||kind!=="scenario-assumption")fail("public v1 numerical inputs must be bounded scenario assumptions");
  return {...q};
 }
 if(!exact(v.disruption,["provision"])||!exact(v.recovery,["provision"]))fail("invalid disruption or recovery assumptions");
 return {version:1,id:v.id,function:v.function,scope:{...v.scope},unit:v.unit,period_minutes:v.period_minutes,threshold:quantity(v.threshold),baseline:quantity(v.baseline),demand:quantity(v.demand),disruption:{provision:quantity(v.disruption.provision)},recovery:{provision:quantity(v.recovery.provision)},provenance:v.provenance.map(p=>({...p})).sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0)};
}

// Compare three explicitly assumed snapshots, not a new clock or transport model.
// A later adapter can consume results of the existing timed model.
export function assessServiceFunction(input){
 const config=validateServiceFunction(input),t=config.threshold.value,d=config.demand.value;
 const rows=[["baseline",config.baseline],["disruption",config.disruption.provision],["recovery",config.recovery.provision]].map(([phase,q])=>{
  const p=q.value;
  return {phase,provision:p,threshold_met:p===null||t===null?null:p>=t,unserved:p===null||d===null?null:Math.max(0,d-p),demand_coverage:p===null||d===null||d===0?null:Math.min(p,d)/d};
 });
 return {model:"bounded-service-function/v1",config,rows};
}

export function syntheticServiceExample(){
 const unit="service-units/period",q=value=>({value,unit,source_id:"fictional-assumptions"});
 return {version:1,id:"fictional-supply",function:"supply-continuity",scope:{kind:"synthetic-region",id:"fictional-region-a",population:null},unit,period_minutes:60,threshold:q(60),baseline:q(100),demand:q(100),disruption:{provision:q(40)},recovery:{provision:q(80)},provenance:[
  {id:"fictional-assumptions",kind:"scenario-assumption",source:"NordicCiv fictional teaching example",date:"2026-11-29",coverage:"Fictional region A; one abstract service per period",rights:"Original project fixture; no third-party data",limitation:"All quantities and threshold are invented; no real-world service or dependency."},
  {id:"dsb-kiks",kind:"documented",source:"https://www.dsb.no/ros-og-beredskap/samfunnssikkerhet-og-samordning/samfunnets-kritiske-funksjoner/",date:"2026-11-29",coverage:"Norwegian methodological context, accessed on stated date",rights:"Link only; no report or dataset redistributed",limitation:"Supports function continuity framing, not the fictional threshold or quantities."},
  {id:"dsb-ros",kind:"documented",source:"https://www.dsb.no/ros-og-beredskap/kommuner/helhetlig-ros-i-kommunen/",date:"2026-11-29",coverage:"Norwegian municipal ROS methodological context, accessed on stated date",rights:"Link only; no report or dataset redistributed",limitation:"Not a formal ROS analysis or compliance claim."}
 ]};
}
