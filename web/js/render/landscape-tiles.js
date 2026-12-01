// Mapped landscape outlines, separate from D04 water and D05 effective materials.
// Drawn through the existing cached static layer interface; no new terrain renderer.
import { TerrainTiles } from "./elevation-tiles.js";
import { boundedGunzip } from "./building-tiles.js";

const SPAN=3.84, MAX_RAW=16*1024*1024;
const LIMITS=Object.freeze({entries:16,bytes:48*1024*1024,requests:2});
const PILOTS={
  "oslo-lillestrom":[154,370,161,375],
  aurland:[106,338,109,341],
  herning:[118,478,121,481],
  bergen:[77,349,80,352],
  eidfjord:[102,351,105,354],
  alesund:[97,291,100,294]
};
const LANDSCAPE_PILOTS = ["oslo-lillestrom", "aurland", "herning"];
const CLASSES=new Map([["forest","Skog"],["cultivated","DyrketMark"],["marsh","Myr"],
  ["open-land","ÅpentOmråde"],["field","Marker:Marker_2026"]]);
const STYLES=[
  ["open-land","rgba(72,80,55,.35)",.65],
  ["forest","rgba(30,65,38,.58)",.85],
  ["marsh","rgba(43,84,81,.60)",.85],
  ["cultivated","rgba(102,76,37,.72)",.95],
  ["field","rgba(101,72,34,.76)",.95]
];
const MAX_PIECES=180000;

export function visibleKind(kind,width) {
  return Number.isFinite(width)&&width>0&&CLASSES.has(kind)&&
    width<=(kind==="field"?3:kind==="open-land"?2:10)+1e-8;
}

const DEFAULT_SOURCE={name:"W02 N50 and W06 Marker", validRegion:region=>region.source?.licence===(region.id==="herning"?"CC0 1.0":"CC BY 4.0")&&(region.id!=="herning"||region.source.year===2026), validFeature:(f,t)=>CLASSES.has(f.kind)&&CLASSES.get(f.kind)===f.sourceClass&&((t.pilot==="herning")===(f.kind==="field"))};
export function validateLandscapeIndex(doc,projection,source=DEFAULT_SOURCE) {
  const pilots = source.pilots ?? LANDSCAPE_PILOTS;
  const tileCount = pilots.reduce((sum, pilot) => {
    const [x0, y0, x1, y1] = PILOTS[pilot];
    return sum + (x1 - x0 + 1) * (y1 - y0 + 1);
  }, 0);
  if(doc?.version!==1||doc.source!==source.name||doc.tileSpanKm!==SPAN||
      JSON.stringify(doc.projection)!==JSON.stringify(projection)||!Array.isArray(doc.tiles)||doc.tiles.length!==tileCount||
      !Array.isArray(doc.regions)||doc.regions.length!==pilots.length)throw Error("Invalid landscape index");
  const ids=new Set();
  for(const region of doc.regions){
    if(!pilots.includes(region.id)||ids.has(region.id)||
      !source.validRegion(region))throw Error("Invalid landscape source");
    ids.add(region.id);
  }
  const seen=new Set();
  for(const t of doc.tiles){
    const b=PILOTS[t.pilot];
    if(!ids.has(t.pilot)||!Number.isInteger(t.x)||!Number.isInteger(t.y)||
      t.x<b[0]||t.x>b[2]||t.y<b[1]||t.y>b[3]||t.level!==0||
      t.key!==("0-"+t.x+"-"+t.y)||seen.has(t.key)||!Number.isInteger(t.bytes)||t.bytes<20||t.bytes>2*1024*1024||
      !Number.isInteger(t.rawBytes)||t.rawBytes<20||t.rawBytes>MAX_RAW||
      !Number.isInteger(t.features)||t.features<0||t.features>12000||
      !Number.isInteger(t.vertices)||t.vertices<0||t.vertices>500000||
      !/^[a-f0-9]{64}$/.test(t.sha256)||t.path!==("tiles/"+t.key+"-"+t.sha256.slice(0,12)+".bin"))
        throw Error("Invalid landscape tile descriptor");
    seen.add(t.key);
  }
  return doc;
}

export async function decodeLandscapeTile(buffer,t,index,source=DEFAULT_SOURCE) {
  if(buffer.byteLength!==t.bytes)throw Error("Incomplete landscape tile");
  const raw=await boundedGunzip(buffer,t.rawBytes);
  if(raw.byteLength!==t.rawBytes)throw Error("Incorrect landscape payload size");
  const doc=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(raw));
  if(doc.version!==1||doc.key!==t.key||!Array.isArray(doc.features)||doc.features.length!==t.features)
    throw Error("Invalid landscape tile payload");
  let vertices=0;
  const p=index.projection;
  const features=doc.features.map((f,i)=>{
    const g=f.geometry;
    if(typeof f.id!=="string"||!f.id||f.id.length>1024||f.part!==i||!source.validFeature(f,t)||
        g?.type!=="LineString"||!Array.isArray(g.coordinates)||g.coordinates.length<2)
      throw Error("Invalid landscape feature");
    if(f.kind==="field"&&(f.attrs?.year!==2026||
      !(f.attrs.cropCode===null||Number.isInteger(f.attrs.cropCode))))throw Error("Invalid Marker source attributes");
    vertices+=g.coordinates.length;
    if(vertices>t.vertices)throw Error("Landscape vertex count exceeds descriptor");
    const path=new Float64Array(g.coordinates.length*2),bounds=[Infinity,Infinity,-Infinity,-Infinity];
    for(let k=0;k<g.coordinates.length;k++){
      const xy=g.coordinates[k];
      if(!Array.isArray(xy)||xy.length!==2||!xy.every(Number.isFinite))throw Error("Invalid landscape coordinate");
      const x=xy[0]/1000-p.x0_km,y=p.y1_km-xy[1]/1000;
      if(x<t.x*SPAN-1e-6||x>(t.x+1)*SPAN+1e-6||y<t.y*SPAN-1e-6||y>(t.y+1)*SPAN+1e-6)
        throw Error("Landscape coordinate outside tile");
      path.set([x,y],k*2);
      bounds[0]=Math.min(bounds[0],x);bounds[1]=Math.min(bounds[1],y);
      bounds[2]=Math.max(bounds[2],x);bounds[3]=Math.max(bounds[3],y);
    }
    return {id:f.id,kind:f.kind,sourceClass:f.sourceClass,attrs:f.attrs,path,bounds};
  });
  if(vertices!==t.vertices)throw Error("Landscape vertex count mismatch");
  // Cache accounting includes serialized payload, typed coordinates and object allowance.
  return {features,vertices,byteLength:raw.byteLength+vertices*16+features.length*256};
}

const FORMAT={
  root:"terrain/landscape/",validate:validateLandscapeIndex,decode:decodeLandscapeTile,
  levelForWidth:w=>w>0&&w<=10+1e-8?0:-1,spacingM:[null],
  fallbackMessage:"Landscape detail could not load. Showing existing terrain."
};

// Intersect a line segment with the padded viewport before any subdivision.
export function clipSegment(ax,ay,bx,by,bounds) {
  let lo=0,hi=1;
  for(const [a,d,min,max] of [[ax,bx-ax,bounds[0],bounds[2]],[ay,by-ay,bounds[1],bounds[3]]]){
    if(!d){if(a<min||a>max)return null;continue;}
    const p=(min-a)/d,q=(max-a)/d;
    lo=Math.max(lo,Math.min(p,q));hi=Math.min(hi,Math.max(p,q));
    if(hi<=lo)return null;
  }
  return [ax+(bx-ax)*lo,ay+(by-ay)*lo,ax+(bx-ax)*hi,ay+(by-ay)*hi];
}

// Split at every 10 m surface sample edge, then classify the centre of each piece.
// This avoids drawing a long segment over a known water cell even if its ends are dry.
export function* surfacePieces(ax,ay,bx,by) {
  const dx=bx-ax,dy=by-ay;
  if(Math.hypot(dx,dy)<1e-10)return;
  const cuts=[0,1];
  for(const [a,b,d] of [[ax,bx,dx],[ay,by,dy]]){
    if(!d)continue;
    for(let n=Math.floor(Math.min(a,b)*100+1e-8)+1;n<Math.max(a,b)*100-1e-8;n++){
      const t=(n/100-a)/d;
      if(t>1e-9&&t<1-1e-9)cuts.push(t);
    }
  }
  cuts.sort((a,b)=>a-b);
  for(let i=1;i<cuts.length;i++){
    const a=cuts[i-1],b=cuts[i];
    if(b-a<1e-9)continue;
    yield [ax+dx*a,ay+dy*a,ax+dx*b,ay+dy*b,ax+dx*(a+b)/2,ay+dy*(a+b)/2];
  }
}

export class LandscapeTiles extends TerrainTiles {
  constructor(projection,onChange,options={}){
    const {format=FORMAT,styles=STYLES,visible=visibleKind,herningGuard=(pilot,kind)=>kind==="field",...loaderOptions}=options;
    super(projection,onChange,format,{limits:LIMITS,...loaderOptions});
    this.styles=styles;this.visible=visible;this.herningGuard=herningGuard;
    this.started=false;this.lastDraw={drawn:0,pieces:0,skippedWater:0,drawnByKind:{},drawMs:0,truncated:false};
  }
  update(vp,pitch=0,enabled=true){
    const width=vp.widthKm??vp.cssW/vp.s;
    const pad=4*Math.tan(pitch*Math.PI/180);
    const inside=Object.entries(PILOTS).some(([id,b])=>width<=(id==="herning"?3:10)+1e-8&&
      vp.x1>=b[0]*SPAN&&vp.x0<=(b[2]+1)*SPAN&&vp.y1+pad>=b[1]*SPAN&&vp.y0-.2<=(b[3]+1)*SPAN);
    const active=enabled&&inside;
    if(active&&!this.started){this.started=true;void this.init();}
    super.update({...vp,widthKm:active?width:Number.MAX_VALUE},pitch);
    for(const [key,t] of this.cache)if(!this.wanted.has(key)){
      this.cache.delete(key);this.bytes-=t.data.byteLength;this.evictions++;
    }
  }
  draw(ctx,vp,fieldLandAt=null){
    const start=performance.now(),width=vp.widthKm??vp.cssW/vp.s;
    const stats={drawn:0,pieces:0,skippedWater:0,drawnByKind:{},drawMs:0,truncated:false};
    this.lastDraw=stats;
    if(!vp.surfaceY||!vp.terrainLandAt||!vp.terrainMaterial||width>10+1e-8)return;
    const active=[...this.wanted].map(k=>this.cache.get(k)).filter(Boolean);
    const box=[vp.x0,vp.y0-.2,vp.x1,vp.y1+4];
    const guard=new Map();
    function land(x,y,field){
      const col=Math.floor(x*100+1e-8),row=Math.floor(y*100+1e-8),key=col+":"+row+":"+field;
      if(!guard.has(key))guard.set(key,!!vp.terrainLandAt((col+.5)/100,(row+.5)/100)&&
        (!field||!fieldLandAt||fieldLandAt((col+.5)/100,(row+.5)/100)));
      return guard.get(key);
    }
    ctx.save();
    try{
      ctx.lineCap="butt";ctx.lineJoin="round";
      for(const [kind,color,px] of this.styles){
        if(!this.visible(kind,width))continue;
        ctx.beginPath();
        let lastX=NaN,lastY=NaN;
        for(const t of active){
          for(const f of t.data.features){
            if(f.kind!==kind)continue;
            const [a,b,c,d]=f.bounds;
            if(c<box[0]||a>box[2]||d<box[1]||b>box[3]||Math.max(c-a,d-b)*vp.s<.65)continue;
            let drawn=false;
            const p=f.path;
            for(let i=2;i<p.length;i+=2){
              const segment=clipSegment(p[i-2],p[i-1],p[i],p[i+1],box);
              if(!segment)continue;
              for(const [x0,y0,x1,y1,mx,my] of surfacePieces(...segment)){
                if(stats.pieces>=MAX_PIECES){stats.truncated=true;break;}
                stats.pieces++;
                if(!land(mx,my,this.herningGuard(t.pilot,kind))){stats.skippedWater++;lastX=lastY=NaN;continue;}
                if(Math.abs(lastX-x0)>1e-9||Math.abs(lastY-y0)>1e-9||!Number.isFinite(lastX))
                  ctx.moveTo(x0,vp.surfaceY(x0,y0));
                ctx.lineTo(x1,vp.surfaceY(x1,y1));
                lastX=x1;lastY=y1;drawn=true;
              }
              if(stats.truncated)break;
            }
            if(drawn){stats.drawn++;stats.drawnByKind[kind]=(stats.drawnByKind[kind]||0)+1;}
            lastX=lastY=NaN;
            if(stats.truncated)break;
          }
          if(stats.truncated)break;
        }
        ctx.strokeStyle=color;ctx.lineWidth=px/vp.s;ctx.stroke();
        if(stats.truncated)break;
      }
    }finally{ctx.restore();stats.drawMs=performance.now()-start;}
  }
  stats(){
    const active=[...this.wanted].map(k=>this.cache.get(k)).filter(Boolean);
    return {...super.stats(),...this.lastDraw,active:active.length,
      pilots:[...new Set(active.map(t=>t.pilot))],
      payloadBytes:active.reduce((n,t)=>n+t.bytes,0),vertices:active.reduce((n,t)=>n+t.data.vertices,0)};
  }
}

export function installLandscapeLayer(app){
  const tiles=new LandscapeTiles(app.w.raw.projection,()=>app.invalidate());
  app.terrain.landscapeStats=()=>tiles.stats();
  app.registerStaticLayer({
    id:"mapped-landscape",z:45,
    draw(ctx,vp,w,o){
      const enabled=!o.lens&&!!vp.terrainMaterial&&!!vp.surfaceY&&!!vp.terrainLandAt;
      if(!o.snapshot)tiles.update(vp,app.cam.pitch,enabled);
      if(!enabled){
        if(!o.snapshot)tiles.lastDraw={drawn:0,pieces:0,skippedWater:0,drawnByKind:{},drawMs:0,truncated:false};
        return;
      }
      // Herning has no official D04 water polygon coverage. Respect effective land,
      // and conservatively omit edges on observed WorldCover permanent water.
      tiles.draw(ctx,vp,(x,y)=>app.terrain.surfaceAt(x,y)?.coverObservation?.code!==80);
    }
  });
  return tiles;
}
