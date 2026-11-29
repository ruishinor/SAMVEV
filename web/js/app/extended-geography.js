// D04/D10: bounded overview water and muted geographical context.
import { OCEAN_DEEP } from "../terrain.js";
import { reliefState } from "../render/art/relief.js";

// Each band adds a small amount of colour to the shared ocean background.
// The darkest band joins the plain ocean at the same colour.
const WATER_TINT=[[12,25,31],[9,19,25],[6,13,18],[3,7,10],[0,0,0]];
const WATER_FADE_KM=560;
const CONTEXT_GREY="#4b504e";
const LAND_BLEND_KM=160;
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
      let x=0,y=0;
      for(let i=0;i<ring.length;i+=2){
        x=(r.delta===true?x:0)+ring[i];
        y=(r.delta===true?y:0)+ring[i+1];
        if(Math.abs(x)>16000||Math.abs(y)>16000)throw Error("Invalid coordinate");
        bounds[0]=Math.min(bounds[0],x);bounds[1]=Math.min(bounds[1],y);bounds[2]=Math.max(bounds[2],x);bounds[3]=Math.max(bounds[3],y);
        if(i)path.lineTo(x,y);
        else path.moveTo(x,y);
      }
      path.closePath();
    }
    return {path,bounds,shade:r.shade===1?1:0,id:r.id,regional:r.delta===true,reliefGap:r.relief_gap===true};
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
  const edgeFade=Array.from({length:Math.max(width,height)},(_,i)=>{
    const t=Math.min(1,(i+.5)*step/WATER_FADE_KM);
    return Math.round(255*t*t*(3-2*t));
  });
  for(let y=0;y<height;y++){
    const r=rows[y];let x=0;
    if(!Array.isArray(r)||r.length%2||r.length>width*2)throw Error("Invalid raster row");
    for(let i=0;i<r.length;i+=2){
      const n=r[i],v=r[i+1];
      if(!Number.isInteger(n)||n<=0||x+n>width||!Number.isInteger(v)||v<0||v>=WATER_TINT.length)throw Error("Invalid raster run");
      const c=WATER_TINT[v];
      const red=OCEAN_DEEP[0]+c[0],green=OCEAN_DEEP[1]+c[1],blue=OCEAN_DEEP[2]+c[2];
      for(let k=0;k<n;k++,x++){
        const j=4*(y*width+x);
        im.data[j]=red;im.data[j+1]=green;im.data[j+2]=blue;
        im.data[j+3]=edgeFade[Math.min(x,y,width-1-x,height-1-y)];
      }
    }
    if(x!==width)throw Error("Incomplete raster row");
  }
  g.putImageData(im,0,0);
  const context=paths(packet.context?.polygons,120000),outline=paths(packet.outline,120000);
  const gaps=context.filter(r=>r.reliefGap);
  const regional=context.filter(r=>r.regional&&!r.reliefGap);
  const gapProbe=document.createElement("canvas").getContext("2d");
  const contextCells=new Map();
  const legacyBlend=new Map();
  const drawSea=(ctx,v)=>{
    if(!overlaps(b,v))return;
    ctx.save();ctx.imageSmoothingEnabled=true;ctx.imageSmoothingQuality="high";
    ctx.drawImage(sea,b[0],b[1],b[2]-b[0],b[3]-b[1]);ctx.restore();
  };
  function drawContext(ctx,v){
    function fill(record){
      ctx.fillStyle=record.shade?CONTEXT_GREY:"#3b464d";
      ctx.fill(record.path,"evenodd");
    }
    // These lake-cut polygons fill explicit source gaps below the legacy
    // relief. Other context stays outside the mainland coverage.
    for(const r of gaps)if(overlaps(r.bounds,v))fill(r);
    const clip=new Path2D();
    clip.rect(v.x0,v.y0,v.x1-v.x0,v.y1-v.y0);
    const a=[Math.max(v.x0,legacy[0]),Math.max(v.y0,legacy[1]),Math.min(v.x1,legacy[2]),Math.min(v.y1,legacy[3])];
    if(a[2]>a[0]&&a[3]>a[1])clip.rect(a[0],a[1],a[2]-a[0],a[3]-a[1]);
    ctx.save();ctx.clip(clip,"evenodd");
    for(const r of context)if(!r.reliefGap&&overlaps(r.bounds,v))fill(r);
    ctx.restore();
  }
  function isMappedReliefGap(cell,x,y){
    if(!contextCells.has(cell)){
      const covered=gaps.some(({bounds:a,path})=>x>=a[0]&&x<=a[2]&&y>=a[1]&&y<=a[3]&&gapProbe.isPointInPath(path,x,y,"evenodd"));
      contextCells.set(cell,covered);
    }
    return contextCells.get(cell);
  }
  function drawLegacyBlend(ctx,v){
    const source=reliefState(),desc=source?.index?.gray;
    if(!source?.gray?._ok||desc?.km_per_px!==1)return;
    const {naturalWidth:w,naturalHeight:h}=source.gray;
    if(w<LAND_BLEND_KM||h<LAND_BLEND_KM||w>2500||h>2500)return;
    const opacity=Math.min(1,Math.max(0,((v.widthKm??v.cssW/v.s)-160)/320));
    if(!opacity)return;
    // Blend only foreign dry ground within the detailed raster. The source
    // alpha keeps its coastline and inland water through this colour change.
    for(const east of [true,false]){
      const x=east?w-LAND_BLEND_KM:0,y=east?0:h-LAND_BLEND_KM;
      const bounds=[x,y,w,h];
      if(!overlaps(bounds,v))continue;
      if(!legacyBlend.has(east)){
        const canvas=document.createElement("canvas");
        canvas.width=w-x;canvas.height=h-y;
        const layer=canvas.getContext("2d");
        layer.translate(-x,-y);
        const fade=layer.createLinearGradient(x,y,east?w:x,east?y:h);
        fade.addColorStop(0,"rgba(75,80,78,0)");
        fade.addColorStop(.45,"rgba(75,80,78,.3)");
        fade.addColorStop(1,CONTEXT_GREY);
        layer.fillStyle=fade;
        const strip={x0:x,y0:y,x1:w,y1:h};
        for(const r of regional)if(overlaps(r.bounds,strip))layer.fill(r.path,"evenodd");
        layer.globalCompositeOperation="destination-in";
        layer.drawImage(source.gray,0,0);
        legacyBlend.set(east,canvas);
      }
      ctx.save();
      ctx.globalAlpha*=opacity;
      ctx.drawImage(legacyBlend.get(east),x,y);
      ctx.restore();
    }
  }
  function drawOutline(ctx,v){
    ctx.fillStyle="#789078";
    for(const r of outline)if(overlaps(r.bounds,v))ctx.fill(r.path,"evenodd");
  }
  return {bounds:b,drawSea,drawContext,drawLegacyBlend,isMappedReliefGap,drawOutline,waterShape:[width,height],contextCount:context.length,outlineCount:outline.length};
}
export function installExtendedGeography(app){
  return app.loadData("extended-geography").then(packet=>{
    if(!packet)return null;
    const geography=prepareExtendedGeography(packet,app.data.world);
    app.registerStaticLayer({id:"north-atlantic-water",z:5,legacySeaOpacity:v=>legacySeaOpacity(v,[0,0,app.data.world.width,app.data.world.height]),draw:(ctx,v)=>geography.drawSea(ctx,v)});
    app.registerStaticLayer({id:"world-context",z:15,draw:(ctx,v)=>geography.drawContext(ctx,v)});
    app.registerStaticLayer({id:"world-context-blend",z:22,draw:(ctx,v,w,o)=>{
      if(!o.lens)geography.drawLegacyBlend(ctx,v);
    }});
    app.minimap.geography=geography;
    app.minimap.rebuild();
    app.invalidate({passive:true});
    return geography;
  }).catch(err=>{console.warn("Extended geography unavailable",err);return null});
}
