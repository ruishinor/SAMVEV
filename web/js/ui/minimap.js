import { OCEAN_DEEP_CSS } from "../terrain.js";

// Minimap: shared geographic overview; show a quiet viewport hint only at useful zoom.
export function viewportMarker(view,bounds,width,height,minSize=5,inset=1.5){
  const bw=bounds.x1-bounds.x0,bh=bounds.y1-bounds.y0;
  const vw=view.x1-view.x0,vh=view.y1-view.y0;
  // Both linear extents must be at least 25% smaller than the overview.
  // Test the actual camera extent before clamping/minimum-size adjustment.
  if(![bw,bh,vw,vh,width,height].every(n=>Number.isFinite(n)&&n>0) ||
     width<=2*inset||height<=2*inset||Math.max(vw/bw,vh/bh)>.75)return null;
  const kx=width/bw,ky=height/bh;
  const edge=(a,min,max)=>Math.max(min,Math.min(max,a));
  const cx=((view.x0+view.x1)/2-bounds.x0)*kx,cy=((view.y0+view.y1)/2-bounds.y0)*ky;
  const w=Math.min(width-2*inset,Math.max(minSize,(view.x1-view.x0)*kx));
  const h=Math.min(height-2*inset,Math.max(minSize,(view.y1-view.y0)*ky));
  return [edge(cx-w/2,inset,width-inset-w),edge(cy-h/2,inset,height-inset-h),w,h];
}
export class Minimap {
  constructor(canvas,world,camera,onJump){
    this.canvas=canvas;this.w=world;this.cam=camera;
    const W=230;
    this.bounds=camera.bounds;
    const bw=this.bounds.x1-this.bounds.x0,bh=this.bounds.y1-this.bounds.y0;
    this.cssW=W;this.cssH=W*bh/bw;
    canvas.style.width=this.cssW+"px";canvas.style.height=this.cssH+"px";
    this.base=document.createElement("canvas");
    this.resizeBackingStore();
    let dragging=false;
    const jump=e=>{
      const r=canvas.getBoundingClientRect();
      if(!r.width||!r.height)return;
      const x=Math.max(0,Math.min(1,(e.clientX-r.left)/r.width));
      const y=Math.max(0,Math.min(1,(e.clientY-r.top)/r.height));
      onJump(this.bounds.x0+x*bw,this.bounds.y0+y*bh);
    };
    canvas.addEventListener("pointerdown",e=>{if(e.button!==0)return;dragging=true;canvas.setPointerCapture(e.pointerId);jump(e)});
    canvas.addEventListener("pointermove",e=>dragging&&jump(e));
    for(const event of ["pointerup","pointercancel","lostpointercapture"])canvas.addEventListener(event,()=>dragging=false);
  }
  resizeBackingStore(){
    const dpr=window.devicePixelRatio||1;
    if(this.dpr===dpr)return false;
    this.dpr=dpr;
    this.base.width=this.canvas.width=Math.max(1,Math.round(this.cssW*dpr));
    this.base.height=this.canvas.height=Math.max(1,Math.round(this.cssH*dpr));
    this.kx=this.canvas.width/(this.bounds.x1-this.bounds.x0);
    this.ky=this.canvas.height/(this.bounds.y1-this.bounds.y0);
    return true;
  }
  rebuild(){
    this.resizeBackingStore();
    const g=this.w.grid,ctx=this.base.getContext("2d"),{kx,ky,bounds}=this;
    ctx.setTransform(1,0,0,1,0,0);ctx.fillStyle=OCEAN_DEEP_CSS;ctx.fillRect(0,0,this.base.width,this.base.height);
    ctx.save();ctx.setTransform(kx,0,0,ky,-bounds.x0*kx,-bounds.y0*ky);
    this.geography?.drawSea(ctx,bounds);this.geography?.drawContext(ctx,bounds);
    ctx.restore();
    const cw=g.W*kx+1,ch=g.H*ky+1;
    for(let i=0;i<g.size;i++){
      if(this.geography&&this.w.water[i]&&this.w.water[i]!==3)continue;
      ctx.fillStyle=this.w.colors[i];
      ctx.fillRect((g.cx(i)-g.W/2-bounds.x0)*kx,(g.cy(i)-g.H/2-bounds.y0)*ky,cw,ch);
    }
    ctx.save();ctx.setTransform(kx,0,0,ky,-bounds.x0*kx,-bounds.y0*ky);
    this.geography?.drawOutline(ctx,bounds);this.territories?.drawOverview(ctx);
    ctx.restore();this.sig="";this.draw();
  }
  draw(){
    if(this.resizeBackingStore()&&this.w.colors){this.rebuild();return;}
    const v=this.cam.surfaceView();
    const sig=`${v.x0},${v.y0},${v.x1},${v.y1}`;
    if(sig===this.sig)return;this.sig=sig;
    const ctx=this.canvas.getContext("2d");
    ctx.setTransform(1,0,0,1,0,0);ctx.drawImage(this.base,0,0);
    const mark=viewportMarker(v,this.bounds,this.canvas.width,this.canvas.height,5*this.dpr,1.5*this.dpr);
    if(!mark)return;
    // Non-interactive secondary cue; no fill, halo or bright outline.
    ctx.strokeStyle="rgba(92,129,139,.65)";
    ctx.lineWidth=1*this.dpr;ctx.strokeRect(...mark);
  }
}
