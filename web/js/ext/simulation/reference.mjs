export function validate(s){
 if(s.schema_version!==1||s.model_kind!=="bounded_simplified_connectivity"||s.result_kind!=="simulation")throw Error("invalid scenario contract");
 const nodes=new Set(),edges=new Set(),bounds=s.geography.bounds_xy;
 if(!Array.isArray(bounds)||bounds.length!==4||!bounds.every(Number.isFinite)||bounds[0]>=bounds[2]||bounds[1]>=bounds[3])throw Error("invalid bounds");
 for(const n of s.nodes){if(typeof n.id!=="string"||!n.id||nodes.has(n.id)||!n.municipality_id||!Number.isFinite(n.x)||!Number.isFinite(n.y)||n.x<bounds[0]||n.x>bounds[2]||n.y<bounds[1]||n.y>bounds[3])throw Error("invalid node");nodes.add(n.id);}
 for(const e of s.edges){if(typeof e.id!=="string"||!e.id||edges.has(e.id)||!nodes.has(e.from)||!nodes.has(e.to)||e.from===e.to||!Number.isSafeInteger(e.baseline_cost_min)||e.baseline_cost_min<=0||typeof e.bidirectional!=="boolean")throw Error("invalid edge");edges.add(e.id);}
 if(!nodes.has(s.geography.origin)||!s.geography.destinations.length||new Set(s.geography.destinations).size!==s.geography.destinations.length||s.geography.destinations.some(d=>!nodes.has(d)||d===s.geography.origin))throw Error("invalid destinations");
 if(!edges.has(s.event.edge_id)||!Number.isSafeInteger(s.event.limited_service_extra_min)||s.event.limited_service_extra_min<0)throw Error("invalid event");
 if(!Array.isArray(s.metrics.thresholds_min)||!s.metrics.thresholds_min.length||new Set(s.metrics.thresholds_min).size!==s.metrics.thresholds_min.length||s.metrics.thresholds_min.some(t=>!Number.isSafeInteger(t)||t<0))throw Error("invalid thresholds");
 if(s.initial_phase!=="baseline"||!["baseline","closed","limited","restored"].every(p=>Object.hasOwn(s.transitions,p)))throw Error("invalid phases");
 for(const [p,actions] of Object.entries(s.transitions)){if(!["baseline","closed","limited","restored"].includes(p))throw Error("invalid phase");for(const [a,next] of Object.entries(actions))if(!Object.hasOwn(s.actions,a)||!Object.hasOwn(s.transitions,next))throw Error("invalid transition");}
 return true;
}

export function legalActions(s,phase){if(!Object.hasOwn(s.transitions,phase))throw Error("unknown phase");return Object.keys(s.transitions[phase]).sort();}

export function applyAction(s,phase,action){if(!legalActions(s,phase).includes(action))throw Error("illegal action");return s.transitions[phase][action];}

export function replay(s,actions){validate(s);return actions.reduce((phase,action)=>applyAction(s,phase,action),s.initial_phase);}

export function activeEdges(s,phase){
 legalActions(s,phase);
 return s.edges.filter(e=>!(phase==="closed"&&e.id===s.event.edge_id)).map(e=>({...e,cost_min:e.baseline_cost_min+(phase==="limited"&&e.id===s.event.edge_id?s.event.limited_service_extra_min:0)}));
}

export function shortestPaths(s,phase,origin=s.geography.origin){
 validate(s);
 return solvePaths(s,activeEdges(s,phase),origin);
}

// Same solver, restricted to existing connection IDs with explicit positive costs.
export function shortestPathsWithCosts(s,costs,origin=s.geography.origin){
 validate(s);if(!(costs instanceof Map)||[...costs].some(([id,cost])=>!s.edges.some(e=>e.id===id)||!Number.isSafeInteger(cost)||cost<=0||cost>1000000))throw Error("Invalid connection costs");
 return solvePaths(s,s.edges.filter(e=>costs.has(e.id)).map(e=>({...e,cost_min:costs.get(e.id)})),origin);
}
// Direction-specific effective costs reuse the same graph solver. null means unavailable.
export function shortestPathsWithDirectionalCosts(s,costs,origin=s.geography.origin){
 validate(s);
 const good=v=>v===null||Number.isSafeInteger(v)&&v>0&&v<=1000000;
 if(!(costs instanceof Map)||[...costs].some(([id,c])=>{const e=s.edges.find(x=>x.id===id);return !e||!c||!good(c.forward)||!good(c.reverse)||!e.bidirectional&&c.reverse!==null;}))throw Error("Invalid directional connection costs");
 return solvePaths(s,s.edges.filter(e=>costs.has(e.id)).map(e=>({...e,cost_min:costs.get(e.id).forward,reverse_cost_min:costs.get(e.id).reverse})),origin);
}
function solvePaths(s,edges,origin){
 const ids=s.nodes.map(n=>n.id).sort();if(!ids.includes(origin))throw Error("unknown origin");
 const distances=new Map(ids.map(id=>[id,Infinity])),previous=new Map(),remaining=new Set(ids),arcs=new Map(ids.map(id=>[id,[]]));
 for(const e of edges){if(e.cost_min!==null)arcs.get(e.from).push({to:e.to,id:e.id,cost:e.cost_min});const reverse=Object.hasOwn(e,"reverse_cost_min")?e.reverse_cost_min:e.cost_min;if(e.bidirectional&&reverse!==null)arcs.get(e.to).push({to:e.from,id:e.id,cost:reverse});}
 for(const list of arcs.values())list.sort((a,b)=>a.to<b.to?-1:a.to>b.to?1:a.id<b.id?-1:a.id>b.id?1:0);
 distances.set(origin,0);
 while(remaining.size){const u=[...remaining].sort((a,b)=>distances.get(a)-distances.get(b)||(a<b?-1:a>b?1:0))[0];if(!Number.isFinite(distances.get(u)))break;remaining.delete(u);
 for(const a of arcs.get(u)){if(!remaining.has(a.to))continue;const candidate=distances.get(u)+a.cost;if(candidate<distances.get(a.to)){distances.set(a.to,candidate);previous.set(a.to,{node:u,edge:a.id});}}}
 return Object.fromEntries(ids.map(id=>{const cost=distances.get(id);if(!Number.isFinite(cost))return [id,{cost_min:null,path_edge_ids:null}];const path=[];let at=id;while(at!==origin){const step=previous.get(at);path.unshift(step.edge);at=step.node;}return [id,{cost_min:cost,path_edge_ids:path}];}));
}

export function evaluate(s,phase){
 const paths=shortestPaths(s,phase),destinations=s.geography.destinations.map(id=>({id,...paths[id]}));
 const reachable=destinations.filter(d=>d.cost_min!==null);
 return {scenario_id:s.id,result_kind:"simulation",phase,origin:s.geography.origin,destinations,reachable_count:reachable.length,destination_count:destinations.length,nearest_cost_min:reachable.length?Math.min(...reachable.map(d=>d.cost_min)):null,within_min:Object.fromEntries(s.metrics.thresholds_min.map(t=>[t,reachable.filter(d=>d.cost_min<=t).length]))};
}

export function runFixtures(s,f){
 let checks=0;const assert=(a,b,msg)=>{if(JSON.stringify(a)!==JSON.stringify(b))throw Error(msg+": "+JSON.stringify(a)+" != "+JSON.stringify(b));checks++;};
 const before=JSON.stringify(s);
 validate(s);
 for(const c of f.cases){const phase=replay(s,c.actions),out=evaluate(s,phase);assert(phase,c.phase,"phase");assert(out.destinations.map(d=>d.cost_min),c.costs,"costs");assert(out.destinations.map(d=>d.path_edge_ids),c.paths,"paths");assert(out.reachable_count,c.reachable,"reachable");assert(out.nearest_cost_min,c.nearest,"nearest");assert(s.metrics.thresholds_min.map(t=>out.within_min[t]),c.within,"thresholds");assert(out,evaluate(s,replay(s,c.actions)),"determinism");}
 for(const c of f.reverse_cases)assert(shortestPaths(s,c.phase,c.origin)[c.destination].cost_min,c.cost,"reverse");
 for(const c of f.illegal_actions){let rejected=false;try{applyAction(s,c.phase,c.action);}catch{rejected=true;}assert(rejected,true,"illegal action");}
 const bad=JSON.parse(before);bad.edges[0].baseline_cost_min=-1;let rejected=false;try{validate(bad);}catch{rejected=true;}assert(rejected,true,"negative cost");
 assert(JSON.stringify(s),before,"source immutability");
 return checks;
}
