// D04/D10: bounded, source-derived overview water and muted geographical context.
// Shared world coordinates. No new simulation grid, observations, network requests or geometry picking.
const PALETTE=[[48,106,148],[32,82,124],[24,66,104],[18,52,86],[14,44,74]];
const box=b=>Array.isArray(b)&&b.length===4&&b.every(Number.isFinite)&&b[2]>b[0]&&b[3]>b[1];
const overlaps=(b,v)=>b[0]<v.x1&&b[2]>v.x0&&b[1]<v.y1&&b[3]>v.y0;
function paths(records,maxVertices){
  if(!Array.isArray(records)||records.length>2000)throw Error("Invalid polygon records");
  let vertices=0;
  return records.map(r=>{
    if(!Array.isArray(r.rings)||!r.rings.length)throw Error("Invalid polygon");
    const path=new Path2D(),bounds=[Infinity,Infinity,-Infinity,-Infinity];
    for(const ring of r.rings){
      if(!Array.isArray(ring)||ring.length<8||ring.length%2||!ring.every(Number.isFinite))throw Error("Invalid ring");
      vertices+=ring.length/2;if(vertices>maxVertices)throw Error("Polygon budget");
      path.moveTo(ring[0],ring[1]);
      for(let i=0;i<ring.length;i+=2){
        const x=ring[i],y=ring[i+1];if(Math.abs(x)>16000||Math.abs(y)>16000)throw Error("Invalid coordinate");
        bounds[0]=Math.min(bounds[0],x);bounds[1]=Math.min(bounds[1],y);bounds[2]=Math.max(bounds[2],x);bounds[3]=Math.max(bounds[3],y);
        if(i)path.lineTo(x,y);
      }
      path.closePath();
    }
    return {path,bounds,shade:r.shade===1?1:0,id:r.id};
  });
}
// At regional/overview scales use one bathymetric image. The legacy texture
// contributes only in a local view safely inside its footprint; never draw
// its rectangular edge across the expanded ocean.
export function legacySeaOpacity(v,legacy){
  const extent=Math.max(v.x1-v.x0,v.y1-v.y0);
  const margin=Math.min(v.x0-legacy[0],v.y0-legacy[1],legacy[2]-v.x1,legacy[3]-v.y1);
  const clamp01=n=>Math.max(0,Math.min(1,n));
  return clamp01((500-extent)/380)*clamp01(margin/120);
}
export function prepareExtendedGeography(packet,world){
  if(packet?.schema_version!==1||!["proj4","x0_km","y1_km"].every(k=>packet.projection?.[k]===world.projection?.[k]))throw Error("Extended geography projection mismatch");
  const legacy=packet.legacy_bounds;
  if(!box(legacy)||legacy.some((v,i)=>v!==[0,0,world.width,world.height][i]))throw Error("Legacy frame mismatch");
  const {bounds:b,step_km:step,width,height,rows}=packet.water||{};
  if(!box(b)||!Number.isFinite(step)||step<=0||!Number.isInteger(width)||!Number.isInteger(height)||width<=0||height<=0||width*height>2000000||
    (b[2]-b[0])/step!==width||(b[3]-b[1])/step!==height||!Array.isArray(rows)||rows.length!==height)throw Error("Invalid water grid");
  const sea=document.createElement("canvas");sea.width=width;sea.height=height;
  const g=sea.getContext("2d"),im=g.createImageData(width,height);
  for(let y=0;y<height;y++){
    const r=rows[y];let x=0;
    if(!Array.isArray(r)||r.length%2||r.length>width*2)throw Error("Invalid raster row");
    for(let i=0;i<r.length;i+=2){
      const n=r[i],v=r[i+1];
      if(!Number.isInteger(n)||n<=0||x+n>width||!Number.isInteger(v)||v<0||v>=PALETTE.length)throw Error("Invalid raster run");
      const c=PALETTE[v];
      for(let k=0;k<n;k++,x++){
        const j=4*(y*width+x);
        im.data[j]=c[0];im.data[j+1]=c[1];im.data[j+2]=c[2];
        // Fade only beyond the expanded region; the legacy raster blends on top.
        im.data[j+3]=Math.round(255*Math.min(1,Math.min(x,y,width-1-x,height-1-y)*step/160));
      }
    }
    if(x!==width)throw Error("Incomplete raster row");
  }
  g.putImageData(im,0,0);
  const context=paths(packet.context?.polygons,120000),outline=paths(packet.outline,120000);
  const drawSea=(ctx,v)=>{
    if(!overlaps(b,v))return;
    ctx.save();ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality="high";
    ctx.drawImage(sea,b[0],b[1],b[2]-b[0],b[3]-b[1]);ctx.restore();
  };
  function drawContext(ctx,v){
    // Preserve the authoritative legacy map where it has coverage. Context is
    // drawn only outside that footprint; territorial packets paint above it.
    const clip=new Path2D();
    clip.rect(v.x0,v.y0,v.x1-v.x0,v.y1-v.y0);
    const a=[Math.max(v.x0,legacy[0]),Math.max(v.y0,legacy[1]),Math.min(v.x1,legacy[2]),Math.min(v.y1,legacy[3])];
    if(a[2]>a[0]&&a[3]>a[1])clip.rect(a[0],a[1],a[2]-a[0],a[3]-a[1]);
    ctx.save();ctx.clip(clip,"evenodd");
    for(const r of context)if(overlaps(r.bounds,v)){ctx.fillStyle=r.shade?"#46525b":"#39454d";ctx.fill(r.path,"evenodd")}
    ctx.restore();
  }
  function drawOutline(ctx,v){
    ctx.fillStyle="#789078";
    for(const r of outline)if(overlaps(r.bounds,v))ctx.fill(r.path,"evenodd");
  }
  return {bounds:b,drawSea,drawContext,drawOutline,waterShape:[width,height],contextCount:context.length,outlineCount:outline.length};
}
export function installExtendedGeography(app){
  return app.loadData("extended-geography").then(packet=>{
    if(!packet)return null;
    const geography=prepareExtendedGeography(packet,app.data.world);
    app.registerStaticLayer({id:"north-atlantic-water",z:5,legacySeaOpacity:v=>legacySeaOpacity(v,[0,0,app.data.world.width,app.data.world.height]),draw:(ctx,v)=>geography.drawSea(ctx,v)});
    app.registerStaticLayer({id:"world-context",z:15,draw:(ctx,v)=>geography.drawContext(ctx,v)});
    app.minimap.geography=geography;
    app.minimap.rebuild();
    app.invalidate();
    return geography;
  }).catch(err=>{console.warn("Extended geography unavailable",err);return null});
}
