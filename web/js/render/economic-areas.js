// D08: mapped economic land-use boundaries; reuse the water-aware landscape renderer.
import {LandscapeTiles,validateLandscapeIndex,decodeLandscapeTile} from "./landscape-tiles.js";
const N50=new Map([["industrial-area","Industriområde"],["quarry-area","Steinbrudd"],["airport-area","Lufthavn"],["runway-area","Rullebane"]]);
const OSM=new Set(["industrial-area","commercial-area"]);
const SOURCE={
 name:"W02 N50 and R02 OSM economic area boundaries",
 pilots:["oslo-lillestrom","aurland","herning","bergen","eidfjord","alesund"],
 validRegion:r=>r.id==="herning"?r.source?.publisher==="OpenStreetMap contributors"&&r.source.licence==="ODbL 1.0":
 r.source?.publisher==="Kartverket N50 Kartdata"&&r.source.licence==="CC BY 4.0",
 validFeature:(f,t)=>t.pilot==="herning"?OSM.has(f.kind)&&f.sourceClass===f.kind&&typeof f.attrs?.sourceId==="string":
 N50.has(f.kind)&&N50.get(f.kind)===f.sourceClass
};
export const validateEconomicIndex=(d,p)=>validateLandscapeIndex(d,p,SOURCE);
export const decodeEconomicTile=(b,t,i)=>decodeLandscapeTile(b,t,i,SOURCE);
const FORMAT={root:"terrain/economic-areas/",validate:validateEconomicIndex,decode:decodeEconomicTile,
 levelForWidth:w=>w>0&&w<=10+1e-8?0:-1,spacingM:[null],
 fallbackMessage:"Mapped economic boundaries could not load. Existing map retained."};
const STYLES=[["industrial-area","rgba(111,70,106,.85)",1.3],["commercial-area","rgba(127,90,55,.8)",1.1],
 ["quarry-area","rgba(112,81,51,.9)",1.25],["airport-area","rgba(70,85,116,.8)",1.3],["runway-area","rgba(65,72,82,.95)",1.45]];
export function installEconomicAreas(app){
 if(!app.terrain.stats()?.available)return null;
 const tiles=new LandscapeTiles(app.w.raw.projection,()=>app.invalidate(),{format:FORMAT,styles:STYLES,
 visible:(k,w)=>Number.isFinite(w)&&w>0&&w<=10,herningGuard:(pilot)=>pilot==="herning",
 limits:{entries:16,bytes:8*1024*1024,requests:2}});
 app.terrain.economicAreaStats=()=>tiles.stats();
 const host=document.getElementById("terrain-status"),link=document.createElement("a");
 link.id="terrain-economic-osm-attribution";link.href="https://www.openstreetmap.org/copyright";link.target="_blank";link.rel="noopener";
 link.textContent="© OpenStreetMap contributors — mapped economic areas";link.hidden=true;
 host?.append(link);
 app.registerStaticLayer({id:"mapped-economic-areas",z:46,
  draw(ctx,vp,w,o){
   const enabled=!o.lens&&!!vp.terrainMaterial&&!!vp.surfaceY&&!!vp.terrainLandAt;
   if(!o.snapshot)tiles.update(vp,app.cam.pitch,enabled);
   if(!enabled){
    if(!o.snapshot){tiles.lastDraw={drawn:0,pieces:0,skippedWater:0,drawnByKind:{},drawMs:0,truncated:false};link.hidden=true;}
    return;
   }
   tiles.draw(ctx,vp,(x,y)=>app.terrain.surfaceAt(x,y)?.coverObservation?.code!==80);
   if(!o.snapshot){const s=tiles.stats();link.hidden=!(s.drawn>0&&s.pilots.includes("herning"));}
  }
 });
 return tiles;
}
