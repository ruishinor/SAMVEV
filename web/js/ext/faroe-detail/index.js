// D10: official Faroese vectors on the existing shared map/static layer and bounded tile loader.
import { TerrainTiles } from "../../render/elevation-tiles.js";
import { boundedGunzip } from "../../render/building-tiles.js";
import { esc } from "../../format.js";

const SPAN=3.84, BOX=[-303.36,986.88,-261.12,1032.96], CAP=32*1024*1024;
const TERMS="https://www.foroyakort.fo/um-foeroyakort/terms-and-conditions-in-english";
const SPECS={
  islands:{kind:"island-area",type:"Polygon",name:"Oyggjar",width:45,entries:12,bytes:24*1024*1024},
  settlements:{kind:"settlement-point",type:"Point",name:"Bygdir",width:30,entries:12,bytes:4*1024*1024},
  roads:{kind:"mapped-road-feature",type:"LineString",name:"Vegir 1.999 og undir",width:15,entries:8,bytes:32*1024*1024},
  buildings:{kind:"building-area",type:"Polygon",name:"Bygningar",width:3,entries:4,bytes:64*1024*1024},
};
const intersects=(vp,b)=>vp.x0<=b[2]&&vp.x1>=b[0]&&vp.y0<=b[3]&&vp.y1>=b[1];
export function validateFaroeIndex(doc,projection,layer) {
  const spec=SPECS[layer],keys=new Set();
  if(!spec||doc?.version!==1||doc.runtimeFormat!=="faroe-source-v1"||doc.source!=="Umhvørvisstovan"||
    doc.dataset!==spec.name||doc.pilot!=="faroe"||doc.layer!==layer||doc.terms!==TERMS||
    doc.replacementCoverage!==false||doc.tileSpanKm!==SPAN||
    doc.projection!==projection.proj4.replace("+units=km","+units=m")||
    !Array.isArray(doc.boundsMapKm)||doc.boundsMapKm.length!==4||doc.boundsMapKm.some((v,i)=>!Number.isFinite(v)||Math.abs(v-BOX[i])>1e-6)||
    !Array.isArray(doc.tiles)||doc.tiles.length>132||doc.tileCount!==doc.tiles.length)
    throw Error("Invalid Faroe tile index");
  for(const t of doc.tiles){
    if(!Number.isInteger(t.x)||!Number.isInteger(t.y)||t.x*SPAN<BOX[0]-1e-6||(t.x+1)*SPAN>BOX[2]+1e-6||
      t.y*SPAN<BOX[1]-1e-6||(t.y+1)*SPAN>BOX[3]+1e-6||
      t.level!==0||t.key!==`0-${t.x}-${t.y}`||keys.has(t.key)||!Number.isInteger(t.features)||t.features<=0||t.features>12000||
      !Number.isInteger(t.bytes)||t.bytes<20||t.bytes>2*1024*1024||!/^[0-9a-f]{64}$/.test(t.sha256)||
      t.path!==`tiles/${t.key}-${t.sha256.slice(0,12)}.bin`) throw Error("Invalid Faroe tile descriptor");
    keys.add(t.key);
  }
  return {...doc,mapProjection:projection};
}
export async function decodeFaroeTile(buffer,t,index){
  if(buffer.byteLength!==t.bytes)throw Error("Incomplete Faroe tile");
  const raw=await boundedGunzip(buffer,CAP),doc=JSON.parse(new TextDecoder("utf-8",{fatal:true}).decode(raw));
  if(doc.version!==1||doc.key!==t.key||!Array.isArray(doc.features)||doc.features.length!==t.features)
    throw Error("Invalid Faroe payload");
  const spec=SPECS[index.layer],p=index.mapProjection,features=[],parts=new Set();
  let vertices=0;
  for(const f of doc.features){
    const g=f.geometry;
    if(f.kind!==spec.kind||g?.type!==spec.type||typeof f.id!=="string"||!f.id.startsWith("us:"+index.layer+":")||
      !Number.isInteger(f.part)||f.part<0||parts.has(f.part))throw Error("Invalid Faroe source identity");
    parts.add(f.part);
    const paths=g.type==="Point"?[[g.coordinates]]:g.type==="LineString"?[g.coordinates]:g.coordinates;
    if(!Array.isArray(paths)||!paths.length)throw Error("Missing Faroe geometry");
    const path=new Path2D(),b=[Infinity,Infinity,-Infinity,-Infinity];
    for(const ring of paths){
      if(!Array.isArray(ring)||ring.length<(g.type==="Polygon"?4:g.type==="LineString"?2:1))throw Error("Short Faroe geometry");
      if(g.type==="Polygon"&&(ring[0][0]!==ring.at(-1)[0]||ring[0][1]!==ring.at(-1)[1]))throw Error("Unclosed Faroe polygon");
      for(let i=0;i<ring.length;i++){
        const xy=ring[i];if(!Array.isArray(xy)||xy.length!==2||!xy.every(Number.isFinite))throw Error("Invalid Faroe coordinate");
        const x=xy[0]/1000-p.x0_km,y=p.y1_km-xy[1]/1000;
        if(x<t.x*SPAN-1e-6||x>(t.x+1)*SPAN+1e-6||y<t.y*SPAN-1e-6||y>(t.y+1)*SPAN+1e-6)throw Error("Faroe feature outside tile");
        b[0]=Math.min(b[0],x);b[1]=Math.min(b[1],y);b[2]=Math.max(b[2],x);b[3]=Math.max(b[3],y);
        if(i===0)path.moveTo(x,y);else path.lineTo(x,y);
        if(++vertices>2000000)throw Error("Faroe vertex cap");
      }
      if(g.type==="Polygon")path.closePath();
    }
    features.push({id:f.id,part:f.part,path,b,name:typeof f.attrs?.stad==="string"?f.attrs.stad:""});
  }
  return {features,vertices,byteLength:raw.byteLength+vertices*24+features.length*256};
}

export function install(app){
  // Assets can merge before the shared-map milestone without affecting the mainland.
  if(!app.territories)return;
  const projection=app.w.raw.projection,loaders={};
  for(const [layer,s] of Object.entries(SPECS)){
    const t=new TerrainTiles(projection,()=>app.invalidate(),{
      root:"terrain/territories/faroe/"+layer+"/",validate:(d,p)=>validateFaroeIndex(d,p,layer),
      decode:decodeFaroeTile,levelForWidth:w=>w<=s.width?0:-1,spacingM:[null],
      fallbackMessage:"Faroese detail unavailable; the overview remains visible."
    },{limits:{entries:s.entries,bytes:s.bytes,requests:1}});
    loaders[layer]=t;
  }
  let active=false;
  app.pedia.addPage("Faroese geographical sources",()=>`
    <h2>Faroese geographical sources</h2><p>Data from the Faroese Environment Agency, Umhvørvisstovan:</p>
    <ul><li>Oyggjar and Bygdir — downloaded 29 November 2026, 01:49 UTC.</li>
    <li>Vegir 1.999 og undir — downloaded 29 November 2026, 01:50 UTC.</li>
    <li>Bygningar — downloaded 29 November 2026, 01:57 UTC.</li></ul>
    <p>Bounded mapped source geometry; not complete territory coverage or navigational charts. Road lines are mapped observations, not routing connections. No height or deck elevation is inferred.</p>
    <p><a href="${TERMS}" target="_blank" rel="noopener noreferrer">Source terms and conditions</a>. No agency endorsement implied.</p>`);
  const credit=app.ui.addTopButton({id:"btn-faroe-source",icon:"pedia",label:"Faroe sources",
    title:"Data from the Faroese Environment Agency, Umhvørvisstovan",onClick:()=>app.pedia.open("Faroese geographical sources")});
  if(credit)credit.hidden=true;
  app.registerStaticLayer({id:"faroe-official-detail",z:74,snapshot:false,
    sig:()=>Object.values(loaders).map(t=>t.revision).join(":"),
    draw(ctx,vp,w,o){
      active=false;
      // No detailed surface heights are available here. Draw only the ground-plane source geometry.
      const eligible=!app.state.lens&&intersects(vp,BOX)&&app.cam.pitch===0;
      for(const [layer,t] of Object.entries(loaders)){
        const spec=SPECS[layer],on=eligible&&vp.widthKm<=spec.width&&vp.s>=8;
        if(on&&!t.started){t.started=true;void t.init();}
        t.update(on?vp:{...vp,widthKm:Infinity},0);
        for(const [key,cached] of t.cache)if(!t.wanted.has(key)){
          t.bytes-=cached.data.byteLength;t.cache.delete(key);t.evictions++;
        }
        if(!on)continue;
        for(const key of t.wanted){
          const tile=t.cache.get(key);if(!tile)continue;
          for(const f of tile.data.features){
            if(!intersects(vp,f.b))continue;
            active=true;
            if(layer==="islands"){
              // Additive mapped land fill only: no negative inference from missing polygons,
              // no strokes along artificial tile edges, no global water-mask replacement.
              ctx.fillStyle="#718a70";ctx.fill(f.path,"evenodd");
            }else if(layer==="roads"){
              if(app.mapArt?.on?.roads===false)continue;
              ctx.strokeStyle="#c9b69d";ctx.lineWidth=1.1/vp.s;ctx.stroke(f.path);
            }else if(layer==="buildings"){
              ctx.fillStyle="#c5b49c";ctx.fill(f.path,"evenodd");
            }else{
              const [x,y]=f.b;
              ctx.beginPath();ctx.arc(x,y,2.6/vp.s,0,Math.PI*2);ctx.fillStyle="#f0d7a2";ctx.fill();
              if(f.name){o.screen();const [sx,sy]=o.toScreen(x,y);ctx.font="11px sans-serif";ctx.textAlign="left";
                ctx.strokeStyle="#203542";ctx.lineWidth=3;ctx.fillStyle="#f5f2e8";ctx.strokeText(f.name,sx+5,sy);ctx.fillText(f.name,sx+5,sy);o.world();}
            }
          }
        }
      }
      if(credit)credit.hidden=!active;
    }
  });
  app.territories.faroeStats=()=>({active,layers:Object.fromEntries(Object.entries(loaders).map(([k,t])=>[k,t.stats()]))});
}
