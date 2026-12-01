// Source-backed territorial relief and local feature packets in the shared map.
import { OCEAN_DEEP_CSS } from "../terrain.js";
const ROOT="data/territory-detail/";
const validBox=b=>Array.isArray(b)&&b.length===4&&b.every(Number.isFinite)&&b[0]<b[2]&&b[1]<b[3];
const overlaps=(b,v)=>b[0]<=v.x1&&b[2]>=v.x0&&b[1]<=v.y1&&b[3]>=v.y0;
const contains=(b,xy)=>xy&&xy[0]>=b[0]&&xy[0]<=b[2]&&xy[1]>=b[1]&&xy[1]<=b[3];
const fileOK=s=>typeof s==="string"&&/^[A-Za-z0-9-]+\.(json|png)$/.test(s);
function pathOf(g){
  const p=new Path2D();
  const line=(coords,closed)=>{if(!coords.length)return;p.moveTo(...coords[0]);for(let i=1;i<coords.length;i++)p.lineTo(...coords[i]);if(closed)p.closePath();};
  if(g.type==="Polygon")for(const ring of g.coordinates)line(ring,true);
  else if(g.type==="MultiPolygon")for(const poly of g.coordinates)for(const ring of poly)line(ring,true);
  else if(g.type==="LineString")line(g.coordinates,false);
  else if(g.type==="MultiLineString")for(const l of g.coordinates)line(l,false);
  return p;
}
const COLORS={"building-area":"#a49380","road-or-path":"#e4d9bf","rail":"#635e57",
  "water-area":"#527f98","waterway-line":"#527f98","coastline-line":"#394d56",
  "pier":"#b2a38b","pier-area":"#b2a38b","quay":"#b2a38b","quay-area":"#b2a38b",
  "bridge":"#d7d1bc","bridge-area":"#d7d1bc","ferry-way":"#91bfd3",
  "aeroway-line":"#aaaeb0","aeroway-area":"#aaaeb0"};
const FAROE_OVERLAY="faroe-official-surface";
const FAROE_ATTRIBUTION="Data from the Faroese Environment Agency, Umhvørvisstovan:";
const FAROE_TERMS="https://www.foroyakort.fo/um-foeroyakort/terms-and-conditions-in-english";
const rank=k=>k==="water-area"?0:k==="waterway-line"||k==="coastline-line"?1:k==="building-area"?4:k==="road-or-path"?3:2;
export function installTerritoryDetail(app,invalidate,projection){
  let index=null;
  const images=new Map(),packets=new Map(),failed=new Set(),pending=new Map(),metrics=[];
  const drawn=new Map();
  const ready=fetch(ROOT+"index.json").then(r=>{if(!r.ok)throw Error("index unavailable");return r.json();}).then(doc=>{
    if(doc.schema_version!==1||!["proj4","x0_km","y1_km"].every(k=>doc.projection?.[k]===projection[k])||
       !Array.isArray(doc.overview)||!Array.isArray(doc.details)||
       doc.overview.some(x=>!validBox(x.bounds)||!fileOK(x.image?.file))||
       doc.details.some(x=>!validBox(x.bounds)||!fileOK(x.packet?.file)||
         (x.overlay!==undefined&&(x.overlay!==FAROE_OVERLAY||x.entity_id!=="territory:FO"||x.id!=="torshavn-official-candidate"||!Number.isInteger(x.packet.bytes)||x.packet.bytes<=0||x.packet.bytes>2*1024*1024))||
         (x.focus&&(!Array.isArray(x.focus.xy)||x.focus.xy.length!==2||!x.focus.xy.every(Number.isFinite)||
           !contains(x.bounds,x.focus.xy)))))throw Error("invalid detail index");
    const overlay=doc.details.find(d=>d.overlay===FAROE_OVERLAY);
    const primary=doc.details.find(d=>d.id==="torshavn"&&!d.overlay);
    if(new Set(doc.details.map(d=>d.id)).size!==doc.details.length||new Set(doc.details.map(d=>d.packet.file)).size!==doc.details.length||
       (overlay&&(!primary||overlay.bounds.some((n,i)=>n!==primary.bounds[i]))))throw Error("invalid overlay registration");
    index=doc;invalidate();
  }).catch(()=>{failed.add("index");});
  function acquire(key,load,store){
    if(pending.has(key)||failed.has(key)||store.has(key))return;
    const start=performance.now();
    const task=load().then(value=>{store.set(key,value);metrics.push({key,durationMs:performance.now()-start});invalidate();}).catch(()=>failed.add(key)).finally(()=>pending.delete(key));
    pending.set(key,task);
  }
  function image(desc){
    if(!desc||!fileOK(desc.file))return null;
    const key=desc.file;
    acquire(key,async()=>{const response=await fetch(ROOT+key);if(!response.ok)throw Error("image unavailable");return createImageBitmap(await response.blob());},images);
    return images.get(key)||null;
  }
  function local(desc){
    const key=desc.packet.file;
    acquire(key,async()=>{
      const response=await fetch(ROOT+key);if(!response.ok)throw Error("packet unavailable");
      const p=await response.json();
      if(p.schema_version!==1||p.id!==desc.id||p.entity_id!==desc.entity_id||!validBox(p.bounds)||
         p.bounds.some((v,i)=>v!==desc.bounds[i])||!Array.isArray(p.features)||p.features.length!==desc.features)
        throw Error("invalid detail packet");
      if(desc.overlay===FAROE_OVERLAY&&(p.attribution!==FAROE_ATTRIBUTION||p.license!==FAROE_TERMS||p.status!=="staging-only"||!Array.isArray(p.sources)||p.features.some(f=>!["building-area","road-or-path"].includes(f.kind))))
        throw Error("invalid official overlay");
      const masks=p.masks?Object.fromEntries(Object.entries(p.masks).map(([k,g])=>[k,pathOf(g)])):null;
      const features=p.features.filter(f=>COLORS[f.kind]).map(f=>({kind:f.kind,path:pathOf(f.geometry)})).sort((a,b)=>rank(a.kind)-rank(b.kind));
      return {p,masks,features};
    },packets);
    return packets.get(key)||null;
  }
  function drawImage(ctx,img,b,smooth=false){
    ctx.imageSmoothingEnabled=smooth;
    ctx.drawImage(img,b[0],b[1],b[2]-b[0],b[3]-b[1]);
  }
  function drawOverview(ctx,v,id,land){
    if(!index)return;
    const opacity=Math.min(1,Math.max(0,(app.cam.w/app.cam.scale-12)/24));
    if(!opacity)return;
    const desc=index.overview.find(x=>x.entity_id===id);
    if(!desc||!overlaps(desc.bounds,v))return;
    const img=image(desc.image);
    if(!img)return;
    ctx.save();ctx.clip(land,"evenodd");ctx.globalAlpha*=opacity;drawImage(ctx,img,desc.bounds);ctx.restore();
  }
  function drawLocal(ctx,v,id,o){
    if(!index||app.cam.w/app.cam.scale>12)return;
    const visible=app.cam.view(), credits=new Set();
    // The official surface is independent; the existing water packet draws over it.
    const details=[...index.details.filter(d=>d.overlay===FAROE_OVERLAY),...index.details.filter(d=>d.overlay!==FAROE_OVERLAY)];
    for(const desc of details){
      if(desc.entity_id!==id||!overlaps(desc.bounds,visible))continue;
      // Never show the official surface without the existing water packet.
      if(desc.overlay===FAROE_OVERLAY&&!local(index.details.find(d=>d.id==="torshavn")))continue;
      const part=local(desc);if(!part)continue;
      ctx.save();
      const counts={};
      if(part.masks){
        const m=part.masks;
        const [left,top,right,bottom]=desc.bounds;
        ctx.save();
        ctx.clip(m.sea,"evenodd");
        ctx.fillStyle=OCEAN_DEEP_CSS;ctx.fillRect(left,top,right-left,bottom-top);
        app.extendedGeography?.drawSea(ctx,v);
        ctx.restore();
        ctx.fillStyle="#789078";ctx.fill(m["coastal-land"],"evenodd");
        const img=image(part.p.image);
        if(img){ctx.save();ctx.clip(m["coastal-land"],"evenodd");drawImage(ctx,img,desc.bounds,part.p.image.style==="shaded-relief");ctx.restore();}
        ctx.fillStyle="#527f98";ctx.fill(m["mapped-inland-water"],"evenodd");
      }
      for(const f of part.features){
        const fill=f.kind.endsWith("-area");
        if(part.masks&&(f.kind==="water-area"||f.kind==="coastline-line"))continue;
        if(f.kind==="building-area"&&app.cam.w/app.cam.scale>2.1)continue;
        ctx.fillStyle=ctx.strokeStyle=COLORS[f.kind];ctx.lineWidth=(f.kind==="road-or-path"?1.3:0.9)/v.s;
        if(f.kind==="ferry-way")ctx.setLineDash([4/v.s,3/v.s]);else ctx.setLineDash([]);
        if(part.masks&&f.kind==="waterway-line"){
          ctx.save();ctx.clip(part.masks["coastal-land"],"evenodd");ctx.stroke(f.path);ctx.restore();
          continue;
        }
        if(fill)ctx.fill(f.path,"evenodd");else ctx.stroke(f.path);
        counts[f.kind]=(counts[f.kind]||0)+1;
      }
      ctx.restore();
      drawn.set(desc.packet.file,counts);
      credits.add(desc.overlay===FAROE_OVERLAY?"The Faroese Environment Agency, Umhvørvisstovan":"© OpenStreetMap contributors · selected detail");
    }
    if(credits.size){
      o.screen();ctx.save();ctx.textAlign="left";ctx.textBaseline="bottom";ctx.font="11px sans-serif";
      ctx.strokeStyle="#26363e";ctx.lineWidth=3;ctx.fillStyle="#fff";
      const [left,bottom]=o.snapshot?[0,v.cssH]:o.toScreen(visible.x0,visible.y1);
      const footer=o.snapshot?12:app.cam.w<=700?112:54;
      [...credits].forEach((text,i)=>{
        const y=bottom-footer-(credits.size-1-i)*13;
        ctx.strokeText(text,left+12,y);ctx.fillText(text,left+12,y);
      });
      ctx.restore();o.world();
    }
  }
  function coastalHit(id,x,y,ctx){
    if(!index||app.cam.w/app.cam.scale>12)return null;
    const desc=index.details.find(d=>d.entity_id===id&&contains(d.bounds,[x,y]));
    const masks=desc&&packets.get(desc.packet.file)?.masks;
    return masks?ctx.isPointInPath(masks["coastal-land"],x,y,"evenodd"):null;
  }
  return {ready,drawOverview,drawLocal,coastalHit,beginFrame:()=>drawn.clear(),
    byId:id=>index?.details.find(x=>x.id===id)||null,
    pilot:(id,place)=>index?.details.find(x=>!x.overlay&&x.entity_id===id&&
      (!place||x.place_id===place.id||contains(x.bounds,place.xy)))||null,
    stats:()=>({index:!!index,images:[...images.keys()],packets:[...packets.keys()],pending:[...pending.keys()],failed:[...failed],metrics:[...metrics],drawn:Object.fromEntries(drawn)})};
}
