// Typed schedule contract for the existing bounded timed experiment, not a topology model.
export const MAX_RESTRICTIONS=32;
const cmp=(a,b)=>a<b?-1:a>b?1:0;
const int=(v,lo,hi)=>Number.isSafeInteger(v)&&v>=lo&&v<=hi;
const exact=(v,ks)=>v!==null&&typeof v==="object"&&!Array.isArray(v)&&Object.keys(v).length===ks.length&&ks.every(k=>Object.hasOwn(v,k));
export function targetCatalog(s){
 const targets=s.edges.map(e=>({kind:"connection",id:e.id,edge_ids:[e.id],label:e.id}));
 // Service identities are packet-local abstractions, not infrastructure or individual departures.
 for(const e of s.edges.filter(e=>["flight","ferry"].includes(e.connection_type)))
  targets.push({kind:"service",id:"service:"+e.id,edge_ids:[e.id],label:"Modelled "+e.connection_type+" service: "+e.id});
 // These source IDs explicitly identify a shared published route in the frozen packets.
 const railSource={"s02a2-oslo-bergen-rail":"f4","s02a2-oslo-stockholm-rail":"sj626"}[s.id];
 if(railSource){
  const rail=s.edges.filter(e=>e.connection_type==="rail"&&e.source_ids?.includes(railSource));
  if(rail.length)targets.push({kind:"service",id:"service:"+railSource,edge_ids:rail.map(e=>e.id),label:"Modelled rail service "+railSource});
  for(const n of s.nodes.filter(n=>n.kind==="station")){
   const members=rail.filter(e=>e.from===n.id||e.to===n.id).map(e=>e.id);
   if(members.length)targets.push({kind:"station-terminal",id:n.id,edge_ids:members,label:n.name+" (selected service stops)"});
  }
 }
 // Synthetic fixture memberships are deliberately not derived from real-world coordinates,
 // port/airport anchors, municipality or proximity. Not accepted from saved configurations.
 if(s.id.startsWith("synthetic:")&&Array.isArray(s.restriction_memberships)){
  for(const t of s.restriction_memberships){
   if(!["service","station-terminal","service-area"].includes(t.kind)||typeof t.id!=="string"||!t.id||typeof t.label!=="string"||!Array.isArray(t.edge_ids)||!t.edge_ids.length||new Set(t.edge_ids).size!==t.edge_ids.length||t.edge_ids.some(id=>!s.edges.some(e=>e.id===id)))throw Error("Invalid synthetic target membership");
   targets.push({...t,edge_ids:[...t.edge_ids]});
  }
 }
 const key=t=>t.kind+":"+t.id;
 if(new Set(targets.map(key)).size!==targets.length)throw Error("Duplicate restriction target");
 return targets.map(t=>({...t,edge_ids:[...t.edge_ids].sort(cmp)})).sort((a,b)=>cmp(key(a),key(b)));
}
export function validateRestrictions(s,items,periods){
 if(!Array.isArray(items)||items.length>MAX_RESTRICTIONS)throw Error("Too many restrictions (maximum 32).");
 const targets=targetCatalog(s),ids=new Set();
 return items.map(r=>{
  if(!exact(r,["id","target","direction","start","end","restore","mode","extra_min","cap"])||typeof r.id!=="string"||!/^r[0-9]{1,4}$/.test(r.id)||ids.has(r.id)||!exact(r.target,["kind","id"]))throw Error("Invalid or duplicate restriction ID.");
  const t=targets.find(x=>x.kind===r.target.kind&&x.id===r.target.id);
  if(!t)throw Error("Restriction target or explicit membership unavailable.");
  if(!["both","forward","reverse"].includes(r.direction)||r.direction==="reverse"&&t.edge_ids.some(id=>!s.edges.find(e=>e.id===id).bidirectional))throw Error("Invalid direction for target.");
  if(!int(r.start,1,periods)||!int(r.end,r.start+1,periods+1)||r.restore!==null&&!int(r.restore,r.start+1,r.end)||!["closed","limited"].includes(r.mode)||!int(r.extra_min,0,720)||!int(r.cap,0,10000)||r.mode==="closed"&&(r.extra_min!==0||r.cap!==0))throw Error("Invalid restriction window, restoration, delay or capacity.");
  ids.add(r.id);return {...r,target:{...r.target}};
 }).sort((a,b)=>cmp(a.id,b.id));
}
export function upgradeRestrictions(items){
 return items.map((r,i)=>({id:"r"+(i+1),target:{kind:"connection",id:r.id},direction:"both",start:r.start,end:r.end,restore:null,mode:r.mode,extra_min:r.extra_min,cap:r.cap}));
}
export function compileRestrictions(s,items){
 const targets=targetCatalog(s);
 return items.map(r=>({...r,edge_ids:targets.find(t=>t.kind===r.target.kind&&t.id===r.target.id).edge_ids}));
}
export function effectiveEdge(e,base,restrictions,period,blocked){
 const active=restrictions.filter(r=>r.edge_ids.includes(e.id)&&period>=r.start&&period<Math.min(r.end,r.restore??r.end));
 const effect=rs=>{
  const closed=rs.some(r=>r.mode==="closed");
  return {cap:blocked||closed?0:Math.min(base,...rs.filter(r=>r.mode==="limited").map(r=>r.cap)),cost:e.baseline_cost_min+rs.filter(r=>r.mode==="limited").reduce((n,r)=>n+r.extra_min,0),closed,restricted:rs.length>0};
 };
 const shared=effect(active.filter(r=>r.direction==="both"));
 const f=effect(active.filter(r=>r.direction!=="reverse"));
 const r=e.bidirectional?effect(active.filter(r=>r.direction!=="forward")):{cap:0,cost:null,closed:false,restricted:false};
 const limit=Math.min(shared.cap,f.cap+r.cap);
 return {id:e.id,limit,cost_min:f.cap>0?f.cost:r.cap>0?r.cost:null,reason:blocked?"dependency":limit===0&&(f.closed||r.closed)?"closed":active.length?"limited":limit===0?"zero-cap":"normal",forward:{cap:f.cap,cost_min:f.cap>0?f.cost:null},reverse:{cap:r.cap,cost_min:r.cap>0?r.cost:null},restriction_ids:active.map(r=>r.id)};
}
