// D04 extended water/context compiler. No runtime acquisition or source mutation.
// Usage: node tools/d04_extended_geography.mjs <directory of exact pinned Natural Earth GeoJSON files> [--check]
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";
import {fileURLToPath} from "node:url";
import {projectionFrom,lonLatToMap} from "../web/js/util/geo.js";
export function compileExtended(world, manifest, packets, sources, project, sourceInfo) {
  const p=world.projection;
  for(const k of ["proj4","x0_km","y1_km"])if(p[k]!==manifest.projection[k])throw Error("Projection mismatch "+k);
  const boxes=manifest.coverage.map(id=>manifest.bounds[id]);
  const step=4, pad=240;
  const bounds=[Math.floor((Math.min(0,...boxes.map(b=>b[0]))-pad)/step)*step,Math.floor((Math.min(0,...boxes.map(b=>b[1]))-pad)/step)*step,Math.ceil((Math.max(world.width,...boxes.map(b=>b[2]))+pad)/step)*step,Math.ceil((Math.max(world.height,...boxes.map(b=>b[3]))+pad)/step)*step];
  const [x0,y0,x1,y1]=bounds, width=(x1-x0)/step,height=(y1-y0)/step;
  if(width*height>2_000_000)throw Error("Raster budget exceeded");
  const depth=new Uint8Array(width*height);
  const polys=g=>g?.type==="Polygon"?[g.coordinates]:g?.type==="MultiPolygon"?g.coordinates:[];
  // Cut only at a parallel safely outside the target raster. This avoids the LAEA
  // antipode and does not introduce a coastline within the bounded source window.
  function cut(ring,minLat){
    const out=[];
    if(ring.length<4)return out;
    for(let i=0;i<ring.length-1;i++){
      const a=ring[i],b=ring[i+1],ai=a[1]>=minLat,bi=b[1]>=minLat;
      if(ai)out.push(a);
      if(ai!==bi){
        const t=(minLat-a[1])/(b[1]-a[1]);
        let d=b[0]-a[0];if(Math.abs(d)>180)d-=Math.sign(d)*360;
        out.push([a[0]+d*t,minLat]);
      }
    }
    if(out.length>=3)out.push(out[0]);
    return out;
  }
  function projected(ring,minLat){
    const r=cut(ring,minLat),out=[];
    for(let i=0;i<r.length-1;i++){
      const a=r[i],b=r[i+1];
      let d=b[0]-a[0];if(Math.abs(d)>180)d-=Math.sign(d)*360;
      const n=Math.max(1,Math.ceil(Math.max(Math.abs(d),Math.abs(b[1]-a[1]))));
      for(let k=0;k<n;k++){
        const t=k/n,v=project(a[0]+d*t,a[1]+(b[1]-a[1])*t);
        if(!v||!Number.isFinite(v.x)||!Number.isFinite(v.y))throw Error("Invalid projected source");
        out.push([v.x,v.y]);
      }
    }
    if(out.length>=3)out.push(out[0]);
    return out;
  }
  function rasterize(poly,value){
    const rows=new Map();
    for(const ring of poly){
      const r=projected(ring,30);
      for(let i=1;i<r.length;i++){
        const a=r[i-1],b=r[i];
        if(a[1]===b[1])continue;
        const start=Math.max(0,Math.ceil((Math.min(a[1],b[1])-y0)/step-.5));
        const end=Math.min(height-1,Math.ceil((Math.max(a[1],b[1])-y0)/step-.5)-1);
        for(let j=start;j<=end;j++){
          const y=y0+(j+.5)*step,x=a[0]+(y-a[1])*(b[0]-a[0])/(b[1]-a[1]);
          if(!rows.has(j))rows.set(j,[]);
          rows.get(j).push(x);
        }
      }
    }
    for(const [j,xs] of rows){
      xs.sort((a,b)=>a-b);
      if(xs.length%2)throw Error("Odd polygon crossing");
      for(let i=0;i<xs.length;i+=2){
        const a=Math.max(0,Math.ceil((xs[i]-x0)/step-.5)),b=Math.min(width,Math.ceil((xs[i+1]-x0)/step-.5));
        if(b>a)depth.fill(value,j*width+a,j*width+b);
      }
    }
  }
  for(let k=0;k<4;k++)for(const f of sources[k].features)for(const poly of polys(f.geometry))rasterize(poly,k+1);
  const rows=[],counts=[0,0,0,0,0];
  for(let j=0;j<height;j++){
    const row=[];let value=depth[j*width],n=0;
    for(let i=0;i<width;i++){
      const v=depth[j*width+i];counts[v]++;
      if(v!==value){row.push(n,value);value=v;n=0}n++;
    }
    row.push(n,value);rows.push(row);
  }
  // Context uses full-world input but clips the far southern cap outside the
  // Nordic camera's navigable region; never project across the LAEA antipode.
  const mapped=new Set(["NOR","SWE","DNK","GRL","FRO","SJM"]);
  const adjacent=new Set(["BEL","BLR","CZE","DEU","EST","FIN","ISL","LTU","LVA","NLD","POL","RUS","UKR"]);
  // The legacy relief explicitly omits these countries. The lake-cut source
  // supplies their context inside the rectangle as well.
  const reliefGaps=new Set(["BLR","RUS","UKR"]);
  function compact(r,tolerance){
    const q=r.map(([x,y])=>[Math.round(x/tolerance)*tolerance,Math.round(y/tolerance)*tolerance]);
    const out=[];
    for(const a of q)if(!out.length||a[0]!==out[out.length-1][0]||a[1]!==out[out.length-1][1])out.push(a);
    if(out.length<4)return [];
    if(out[0][0]!==out[out.length-1][0]||out[0][1]!==out[out.length-1][1])out.push(out[0]);
    return out.flat();
  }
  function deltaRing(ring){
    return ring.map((coordinate,i)=>i<2?coordinate:coordinate-ring[i-2]);
  }
  const context=[];
  for(const [features,regional] of [[sources[4].features,false],[sources[5].features,true]]){
    for(const f of features){
      const code=f.properties.ADM0_A3;
      if(mapped.has(code)||adjacent.has(code)!==regional)continue;
      for(const poly of polys(f.geometry)){
        const rings=poly.map(r=>compact(projected(r,-35),2)).filter(r=>r.length>=8);
        if(!rings.length)continue;
        const record={shade:f.properties.CONTINENT==="Europe"?1:0,rings:regional?rings.map(deltaRing):rings};
        if(regional)record.delta=true;
        if(reliefGaps.has(code))record.relief_gap=true;
        context.push(record);
      }
    }
  }
  const outline=[];
  for(const packet of packets){
    const land=packet.land[0];
    for(const poly of polys(land.geometry)){
      const rings=poly.map(r=>compact(r,0.5)).filter(r=>r.length>=8);
      if(rings.length)outline.push({id:packet.entity_id,rings});
    }
  }
  return {schema_version:1,projection:{proj4:p.proj4,x0_km:p.x0_km,y1_km:p.y1_km},legacy_bounds:[0,0,world.width,world.height],water:{bounds,step_km:step,width,height,rows,counts,classification:"Selected Natural Earth depth contours; 0 is outside the four selected bands, not measured depth."},context:{source_latitude_floor:-35,polygons:context,meaning:"Generalized non-interactive context only; not territorial observations."},outline,sources:sourceInfo};
}
const sourceInfo=[
  {
    "name": "K_200",
    "git_blob_sha1": "52b2085636b1104d2c4bc1ac5e416965bc5c89ac",
    "path": "geojson/ne_10m_bathymetry_K_200.geojson",
    "version": "v5.1.2",
    "publisher": "Natural Earth",
    "license": "Public domain"
  },
  {
    "name": "J_1000",
    "git_blob_sha1": "72c01420ce8a2dbff7898300ef6bfb7065e7f210",
    "path": "geojson/ne_10m_bathymetry_J_1000.geojson",
    "version": "v5.1.2",
    "publisher": "Natural Earth",
    "license": "Public domain"
  },
  {
    "name": "I_2000",
    "git_blob_sha1": "5e67422c79949abd6a91adabbea203d293c48d70",
    "path": "geojson/ne_10m_bathymetry_I_2000.geojson",
    "version": "v5.1.2",
    "publisher": "Natural Earth",
    "license": "Public domain"
  },
  {
    "name": "H_3000",
    "git_blob_sha1": "d0b5795bfa4cfc6f23b5360c248a949daf853269",
    "path": "geojson/ne_10m_bathymetry_H_3000.geojson",
    "version": "v5.1.2",
    "publisher": "Natural Earth",
    "license": "Public domain"
  },
  {
    "name": "context",
    "git_blob_sha1": "1e6ab74c7042f97013be69ceec798be8e1aff27d",
    "path": "geojson/ne_110m_admin_0_countries.geojson",
    "version": "v5.1.2",
    "publisher": "Natural Earth",
    "license": "Public domain"
  },
  {
    "name": "regional_context",
    "git_blob_sha1": "b1b4126e95fecca261e8e0c198357531df5f5a91",
    "path": "geojson/ne_10m_admin_0_countries_lakes.geojson",
    "version": "v5.1.2",
    "publisher": "Natural Earth",
    "license": "Public domain"
  }
];
const ROOT=path.resolve(path.dirname(fileURLToPath(import.meta.url)),"..");
const read=p=>JSON.parse(fs.readFileSync(p,"utf8"));
if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const dir=process.argv[2];if(!dir||dir.startsWith("--"))throw Error("Supply source directory");
  const world=read(path.join(ROOT,"web/data/world.json"));
  const manifest=read(path.join(ROOT,"web/data/north-atlantic.json"));
  const packets=manifest.coverage.map(id=>read(path.join(ROOT,"web/data/territories",id.split(":")[1]+".json")));
  const sources=sourceInfo.map(s=>{
    const bytes=fs.readFileSync(path.join(dir,path.basename(s.path)));
    const h=crypto.createHash("sha1").update("blob "+bytes.length+"\0").update(bytes).digest("hex");
    if(h!==s.git_blob_sha1)throw Error("Source blob mismatch: "+s.name);
    return JSON.parse(bytes.toString("utf8"));
  });
  const projection=projectionFrom(world);
  const packet=compileExtended(world,manifest,packets,sources,(lon,lat)=>lonLatToMap(projection,lon,lat),sourceInfo);
  const output=path.join(ROOT,"web/data/extended-geography.json");
  const content=JSON.stringify(packet)+"\n";
  if(process.argv.includes("--check")){
    if(fs.readFileSync(output,"utf8")!==content)throw Error("Compiled geography differs");
  }else fs.writeFileSync(output,content);
  console.log(JSON.stringify({bounds:packet.water.bounds,shape:[packet.water.width,packet.water.height],counts:packet.water.counts,bytes:Buffer.byteLength(content)}));
}
