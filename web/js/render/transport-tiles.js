// D07 — source-specific transport detail on the existing bounded terrain tile loader.
import { TerrainTiles } from "./elevation-tiles.js";
import { LOCAL_N50_BOUNDS, boundedGunzip } from "./building-tiles.js";
import { esc } from "../format.js";

const SPAN=3.84, CAP=32*1024*1024;
const LIMITS=Object.freeze({entries:16,bytes:32*1024*1024,requests:2});
const SPECS={
 n50:{source:"Kartverket N50 Kartdata",licence:"CC BY 4.0",pilot:"oslo-lillestrom",bounds:[591.36,1420.8,622.08,1443.84],count:48,roles:new Set(["road","rail","ferry","station","road-barrier","dam","quay","pier","floating-pier"])},
 "n50-bergen":{source:"Kartverket N50 Kartdata",licence:"CC BY 4.0",pilot:"bergen",bounds:LOCAL_N50_BOUNDS.bergen,count:16,roles:new Set(["road","rail","ferry","station","quay","floating-pier"])},
 "n50-eidfjord":{source:"Kartverket N50 Kartdata",licence:"CC BY 4.0",pilot:"eidfjord",bounds:LOCAL_N50_BOUNDS.eidfjord,count:16,roles:new Set(["road","ferry","quay"])},
 "n50-alesund":{source:"Kartverket N50 Kartdata",licence:"CC BY 4.0",pilot:"alesund",bounds:LOCAL_N50_BOUNDS.alesund,count:16,roles:new Set(["road","ferry","quay","floating-pier"])},
 osm:{source:"OpenStreetMap contributors",licence:"ODbL 1.0",pilot:"herning",bounds:[453.12,1835.52,468.48,1850.88],count:16,roles:new Set(["road-or-path","rail","crossing-point","bridge","pier","quay"])},
 "nvdb-oslo":{source:"Statens vegvesen, Nasjonal vegdatabank",licence:"NLOD 1.0",pilot:"oslo-lillestrom",bounds:[591.36,1420.8,622.08,1443.84],count:48,roles:new Set(["bridge","tunnel"])},
 "nvdb-aurland":{source:"Statens vegvesen, Nasjonal vegdatabank",licence:"NLOD 1.0",pilot:"aurland",bounds:[407.04,1297.92,422.4,1313.28],count:16,roles:new Set(["bridge","tunnel"])}
};
export function validateTransportIndex(doc,projection,provider){
 const s=SPECS[provider], keys=new Set();
 if(!s||doc?.version!==1||doc.source!==s.source||doc.licence!==s.licence||doc.pilot!==s.pilot||
 doc.tileSpanKm!==SPAN||doc.replacementCoverage!==false||doc.projection!==projection.proj4.replace("+units=km","+units=m")||
 !Array.isArray(doc.boundsMapKm)||doc.boundsMapKm.length!==4||doc.boundsMapKm.some((v,i)=>!Number.isFinite(v)||Math.abs(v-s.bounds[i])>1e-6)||
 !Array.isArray(doc.tiles)||doc.tiles.length!==s.count||doc.tileCount!==s.count)throw Error("Invalid transport index");
 for(const t of doc.tiles){
  if(!Number.isInteger(t.x)||!Number.isInteger(t.y)||t.x*SPAN<s.bounds[0]-1e-6||(t.x+1)*SPAN>s.bounds[2]+1e-6||
  t.y*SPAN<s.bounds[1]-1e-6||(t.y+1)*SPAN>s.bounds[3]+1e-6||t.level!==0||t.key!==`0-${t.x}-${t.y}`||keys.has(t.key)||
  !Number.isInteger(t.features)||t.features<0||t.features>12000||!Number.isInteger(t.bytes)||t.bytes<20||t.bytes>2*1024*1024||
  !/^[a-f0-9]{64}$/.test(t.sha256)||t.path!==`tiles/${t.key}-${t.sha256.slice(0,12)}.bin`)throw Error("Invalid transport tile descriptor");
  keys.add(t.key);
 }
 return {...doc,provider,mapProjection:projection};
}
export async function decodeTransportTile(buffer,t,index){
 if(buffer.byteLength!==t.bytes)throw Error("Incomplete transport tile");
 const raw=await boundedGunzip(buffer,CAP),doc=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(raw));
 if(doc.version!==1||doc.key!==t.key||!Array.isArray(doc.features)||doc.features.length!==t.features)throw Error("Invalid transport payload");
 const features=[],parts=new Set(),p=index.mapProjection;let vertices=0;
 for(const f of doc.features){
  if(!SPECS[index.provider].roles.has(f.kind)||typeof f.id!=="string"||!f.id||!Number.isInteger(f.part)||f.part<0||parts.has(f.part)||!f.attrs||typeof f.attrs!=="object"||Array.isArray(f.attrs))throw Error("Invalid transport identity");
  parts.add(f.part);
  const g=f.geometry,b=[Infinity,Infinity,-Infinity,-Infinity];
  if(!["Point","LineString","Polygon"].includes(g?.type))throw Error("Unsupported transport geometry");
  const paths=g.type==="Point"?[[g.coordinates]]:g.type==="LineString"?[g.coordinates]:g.coordinates;
  if(!Array.isArray(paths)||!paths.length)throw Error("Missing transport geometry");
  const rings=paths.map(path=>{
   if(!Array.isArray(path)||path.length<(g.type==="Polygon"?4:g.type==="LineString"?2:1))throw Error("Short transport geometry");
   const a=new Float64Array(path.length*2);
   for(let i=0;i<path.length;i++){
    const xy=path[i];if(!Array.isArray(xy)||xy.length!==2||!xy.every(Number.isFinite))throw Error("Invalid transport coordinate");
    const x=xy[0]/1000-p.x0_km,y=p.y1_km-xy[1]/1000;
    if(x<t.x*SPAN-1e-6||x>(t.x+1)*SPAN+1e-6||y<t.y*SPAN-1e-6||y>(t.y+1)*SPAN+1e-6)throw Error("Transport outside tile");
    a.set([x,y],2*i);b[0]=Math.min(b[0],x);b[1]=Math.min(b[1],y);b[2]=Math.max(b[2],x);b[3]=Math.max(b[3],y);
   }
   if(g.type==="Polygon"&&(a[0]!==a[a.length-2]||a[1]!==a[a.length-1]))throw Error("Unclosed transport polygon");
   vertices+=path.length;return a;
  });
  features.push({id:f.id,part:f.part,provider:index.provider,kind:f.kind,sourceClass:f.sourceClass,medium:f.medium,attrs:f.attrs,type:g.type,rings,bounds:b});
 }
 return {features,vertices,byteLength:raw.byteLength+vertices*16+features.length*256};
}
const affirmative=v=>typeof v==="string"&&!["","no","false","0"].includes(v.toLowerCase());
export function transportStyle(f,width,on){
 const a=f.attrs||{},k=f.kind,osm=f.provider==="osm",nvdb=f.provider?.startsWith("nvdb-");
 const under=osm?affirmative(a.tunnel)||affirmative(a.covered):["underground","enclosed"].includes(f.medium);
 const elevated=osm?affirmative(a.bridge)||Number(a.layer)>0:f.medium==="elevated";
 let color,px=1,dash=[],label=k;
 if(nvdb){
  if(!on.roads||width>10)return null;
  color=k==="bridge"?"#916d4b":"#776a84";px=k==="bridge"?2.2:2.8;dash=k==="tunnel"?[2,4]:[];label=k==="bridge"?"Mapped NVDB bridge":"Mapped NVDB tunnel reference";
 }else if(k==="road"||k==="road-or-path"){
  if(!on.roads)return null;
  const path=osm?["footway","path","cycleway","steps","bridleway","track","pedestrian"].includes(a.highway):["gangOgSykkelveg","gangveg","sti","traktorveg"].some(x=>x.toLowerCase()===String(a.typeveg).toLowerCase());
  const major=osm?["motorway","trunk","primary","secondary","motorway_link","trunk_link","primary_link"].includes(a.highway):["E","R"].includes(String(a.vegkategori).toUpperCase());
  if(width>(path?3:major?30:10))return null;
  color=path?"#b8a58c":major?"#d9ba86":"#c6b39c";px=path?0.85:major?2.1:1.25;label=path?"Path":"Road";
 }else if(k==="rail"){
  if(!on.rail||width>30)return null;color="#6e6260";px=1.8;dash=[5,2];label="Railway";
 }else if(k==="ferry"){
  if(!on.hubs||width>30)return null;color="#7da9bd";px=1.5;dash=[7,5];label="Ferry connection";
 }else if(k==="station"){
  if(!on.rail||width>10)return null;color="#685b57";px=2.7;label="Station";
 }else if(k==="crossing-point"||k==="road-barrier"||k==="bridge"){
  if(!on.roads||width>3)return null;color="#78695c";px=2;label=k==="bridge"?"Mapped bridge":k==="crossing-point"?"Mapped crossing":"Road barrier";
 }else{
  if(!on.hubs||width>10)return null;color="#9d8d77";px=1.5;label=k;
 }
 if(under){if(width>3)return null;dash=[2,4];color="#877e79";label+=" (underground or enclosed trace)";}
 else if(elevated&&k!=="bridge"){dash=[4,2];label+=" (elevated trace)";}
 return {color,px,dash,label,under,elevated};
}
const dist=(px,py,ax,ay,bx,by)=>{const dx=bx-ax,dy=by-ay,d=dx*dx+dy*dy,u=d?Math.max(0,Math.min(1,((px-ax)*dx+(py-ay)*dy)/d)):0;return Math.hypot(px-ax-u*dx,py-ay-u*dy);};
class TransportTiles extends TerrainTiles{
 constructor(provider,projection,change){
  const s=SPECS[provider];
  super(projection,change,{root:`terrain/transport/${provider}/`,validate:(d,p)=>validateTransportIndex(d,p,provider),decode:decodeTransportTile,levelForWidth:w=>w<=(provider.startsWith("nvdb-")?10:30)?0:-1,spacingM:[null],fallbackMessage:"Detailed transport could not load. Existing connections remain."},{limits:LIMITS});
  this.provider=provider;this.bounds=s.bounds;this.started=false;this.rendered=[];
 }
 update(vp,pitch){
  this.rendered=[];
  const [a,b,c,d]=this.bounds,inside=vp.x1>=a&&vp.x0<=c&&vp.y1+4*Math.tan(pitch*Math.PI/180)>=b&&vp.y0-0.2<=d;
  const v=inside?vp:{...vp,widthKm:Infinity};
  if(!this.started&&this.format.levelForWidth(v.widthKm)>=0){this.started=true;void this.init();}
  super.update(v,pitch);
  for(const [key,t] of this.cache)if(!this.wanted.has(key)){this.bytes-=t.data.byteLength;this.cache.delete(key);this.evictions++;}
 }
 draw(ctx,vp,on){
  this.rendered=[];
  if(!vp.surfaceY||vp.widthKm>30)return;
  ctx.save();ctx.lineCap="round";ctx.lineJoin="round";
  for(const key of this.wanted){
   const tile=this.cache.get(key);if(!tile)continue;
   for(const f of tile.data.features){
    const [a,b,c,d]=f.bounds;if(c<vp.x0||a>vp.x1||d<vp.y0-.2||b>vp.y1+4)continue;
    const style=transportStyle(f,vp.widthKm,on);if(!style)continue;
    ctx.strokeStyle=ctx.fillStyle=style.color;ctx.lineWidth=style.px/vp.s;ctx.setLineDash(style.dash.map(n=>n/vp.s));
    ctx.beginPath();
    for(const r of f.rings){
     const y=vp.surfaceY(r[0],r[1]);
     if(f.type==="Point"){ctx.arc(r[0],y,style.px/vp.s,0,Math.PI*2);continue;}
     ctx.moveTo(r[0],y);
     for(let i=2;i<r.length;i+=2)ctx.lineTo(r[i],vp.surfaceY(r[i],r[i+1]));
     if(f.type==="Polygon")ctx.closePath();
    }
    if(f.type==="Point")ctx.fill();else ctx.stroke();
    this.rendered.push({f,style});
   }
  }
  ctx.restore();
 }
 hit(mx,my,cam){
  const [x,y]=cam.toWorld(mx,my),pad=8/cam.scale;
  let best=null,bestDistance=5;
  for(const {f,style} of this.rendered){
   const [a,b,c,d]=f.bounds;if(x<a-pad||x>c+pad||y<b-pad||y>d+pad)continue;
   for(const r of f.rings){
    let [ax,ay]=cam.toScreenSurface(r[0],r[1]);
    if(r.length===2){const v=Math.hypot(mx-ax,my-ay);if(v<bestDistance){bestDistance=v;best={...f,label:style.label};}}
    for(let i=2;i<r.length;i+=2){const [bx,by]=cam.toScreenSurface(r[i],r[i+1]),v=dist(mx,my,ax,ay,bx,by);
     if(v<bestDistance){bestDistance=v;best={...f,label:style.label};}ax=bx;ay=by;}
   }
  }
  return best;
 }
 stats(){const active=[...this.wanted].map(k=>this.cache.get(k)).filter(Boolean);return {...super.stats(),active:active.length,drawn:this.rendered.length,payloadBytes:active.reduce((n,t)=>n+t.bytes,0),kinds:[...new Set(this.rendered.map(r=>r.f.kind))]};}
}
export class TransportLayers{
 constructor(projection,change){
  this.n50=new TransportTiles("n50",projection,change);
  this.n50Bergen=new TransportTiles("n50-bergen",projection,change);
  this.n50Eidfjord=new TransportTiles("n50-eidfjord",projection,change);
  this.n50Alesund=new TransportTiles("n50-alesund",projection,change);
  this.osm=new TransportTiles("osm",projection,change);
  this.nvdbOslo=new TransportTiles("nvdb-oslo",projection,change);
  this.nvdbAurland=new TransportTiles("nvdb-aurland",projection,change);
  this.sources=[this.n50,this.n50Bergen,this.n50Eidfjord,this.n50Alesund,this.osm,this.nvdbOslo,this.nvdbAurland];
 }
 update(vp,pitch){for(const s of this.sources)s.update(vp,pitch);}
 draw(ctx,vp,on){for(const s of this.sources)s.draw(ctx,vp,on);}
 hit(mx,my,cam){for(const s of [...this.sources].reverse()){const hit=s.hit(mx,my,cam);if(hit)return hit;}return null;}
 stats(){return {n50:this.n50.stats(),n50Bergen:this.n50Bergen.stats(),n50Eidfjord:this.n50Eidfjord.stats(),n50Alesund:this.n50Alesund.stats(),
  osm:this.osm.stats(),nvdbOslo:this.nvdbOslo.stats(),nvdbAurland:this.nvdbAurland.stats()};}
}
export function transportTooltip(f){
 const src=f.provider==="osm"?"© OpenStreetMap contributors (ODbL)":f.provider.startsWith("nvdb-")?"Statens vegvesen, NVDB (NLOD 1.0)":"Kartverket N50 (CC BY 4.0)";
 const a=f.attrs||{},detail=a.name||a.highway||a.railway||a.typeveg||a.anleggstype||f.sourceClass||"";
 return `<b>${esc(f.label)}</b><br>${esc(detail)}<br><span class="muted">${esc(src)} · ${esc(f.id)}<br>Mapped geometry; no routing or deck height.</span>`;
}
