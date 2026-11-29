/** Optional display geometry; no effect on scenario IDs, costs, routing or saves. */
export function projectRouteGeometry(packet,scenario,positions,project,world){
  if(packet?.schema_version!==1||packet.scenario_id!==scenario.id||packet.geometry_kind!=="published_scheduled_service_pattern"||packet.coordinate_system!=="EPSG:4326"||!packet.edges||!packet.anchors)return null;
  const anchors=new Map(),edges=new Map(),nodeIds=new Set(scenario.nodes.map(n=>n.id));
  const point=p=>{if(!Array.isArray(p)||p.length!==2||!p.every(Number.isFinite)||Math.abs(p[0])>180||Math.abs(p[1])>90)return null;const q=project(p);return q&&Number.isFinite(q.x)&&Number.isFinite(q.y)&&q.x>=0&&q.y>=0&&q.x<=world.width&&q.y<=world.height?q:null;};
  for(const [id,coord] of Object.entries(packet.anchors)){
    if(!nodeIds.has(id))return null;
    const p=point(coord),base=positions.get(id);
    if(!p||!base||Math.hypot(p.x-base.x,p.y-base.y)>.5)return null;
    anchors.set(id,p);
  }
  let total=0;
  for(const [id,route] of Object.entries(packet.edges)){
    const edge=scenario.edges.find(e=>e.id===id);
    if(!edge||edge.connection_type==="transfer"||route?.from!==edge.from||route?.to!==edge.to||!Array.isArray(route.coordinates)||route.coordinates.length<2)return null;
    total+=route.coordinates.length;if(total>2048)return null;
    const pts=route.coordinates.map(point),a=anchors.get(edge.from),b=anchors.get(edge.to);
    if(pts.some(p=>!p)||!a||!b||Math.hypot(pts[0].x-a.x,pts[0].y-a.y)>.001||Math.hypot(pts.at(-1).x-b.x,pts.at(-1).y-b.y)>.001)return null;
    edges.set(id,pts);
  }
  if(!edges.size)return null;
  // A node is relocated for display only when every incident non-transfer edge
  // has traced geometry, avoiding misleading gaps in mixed fallback packets.
  for(const id of anchors.keys())if(scenario.edges.some(e=>(e.from===id||e.to===id)&&!edges.has(e.id)))return null;
  return {anchors,edges};
}
export function distanceToPolyline(a,points){
  let best=Infinity;
  for(let i=1;i<points.length;i++){
    const p=points[i-1],q=points[i],dx=q[0]-p[0],dy=q[1]-p[1],den=dx*dx+dy*dy;
    if(!den)continue;
    const t=Math.max(0,Math.min(1,((a[0]-p[0])*dx+(a[1]-p[1])*dy)/den));
    best=Math.min(best,Math.hypot(a[0]-p[0]-t*dx,a[1]-p[1]-t*dy));
  }
  return best;
}
