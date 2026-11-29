import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {LandscapeTiles,validateLandscapeIndex,decodeLandscapeTile,surfacePieces,visibleKind,clipSegment} from "../web/js/render/landscape-tiles.js";
const root=new URL("../web/terrain/landscape/",import.meta.url);
const projection=JSON.parse(readFileSync(new URL("../web/terrain/index.json",import.meta.url))).projection;
const index=validateLandscapeIndex(JSON.parse(readFileSync(new URL("index.json",root))),projection);
test("all 80 source boundary tiles have matching bytes, hashes, source classes and coordinates",async()=>{
  let total=0;
  const counts={};
  for(const t of index.tiles){
    const b=readFileSync(new URL(t.path,root));total+=b.length;
    assert.equal(createHash("sha256").update(b).digest("hex"),t.sha256);
    const d=await decodeLandscapeTile(Uint8Array.from(b).buffer,t,index);
    assert.equal(d.vertices,t.vertices);
    for(const f of d.features)counts[f.kind]=(counts[f.kind]||0)+1;
  }
  assert.equal(total,13241715);
  for(const k of ["field","forest","marsh","cultivated","open-land"])assert.ok(counts[k]>0);
});
test("scale filters and grid subdivision preserve exact water-cell transitions",()=>{
  assert.equal(visibleKind("field",3),true);assert.equal(visibleKind("field",3.01),false);
  assert.equal(visibleKind("forest",10),true);assert.equal(visibleKind("forest",10.01),false);
  assert.equal(visibleKind("open-land",2),true);assert.equal(visibleKind("open-land",2.01),false);
  const pieces=[...surfacePieces(0.005,0.005,0.035,0.005)];
  assert.equal(pieces.length,4);
  assert.deepEqual(pieces.map(p=>Math.floor(p[4]*100)),[0,1,2,3]);
  assert.deepEqual(clipSegment(-1,0.5,2,0.5,[0,0,1,1]),[0,0.5,1,0.5]);
});
test("draw skips intervening water and leaves source material untouched",()=>{
  const tiles=new LandscapeTiles(projection);const key="0-118-478";
  tiles.wanted.add(key);tiles.cache.set(key,{key,pilot:"herning",bytes:1,data:{vertices:2,byteLength:1,features:[
    {id:"test",kind:"field",path:new Float64Array([453.125,1835.525,453.155,1835.525]),bounds:[453.125,1835.525,453.155,1835.525]}
  ]}});
  const segments=[];let at;
  const ctx={save(){},restore(){},beginPath(){},moveTo(x,y){at=[x,y]},lineTo(x,y){segments.push([at,[x,y]]);at=[x,y]},stroke(){}};
  const vp={widthKm:2,s:720,x0:453,y0:1835,x1:455,y1:1837,terrainMaterial:true,surfaceY:(x,y)=>y,
    terrainLandAt:x=>Math.floor(x*100)!==45313};
  tiles.draw(ctx,vp);
  assert.equal(tiles.stats().skippedWater,1);
  assert.equal(tiles.stats().drawn,1);
  assert.ok(segments.every(([a,b])=>!(a[0]<453.14&&b[0]>453.13)));
  tiles.draw(ctx,{...vp,widthKm:11});assert.equal(tiles.stats().drawn,0);
  tiles.draw(ctx,vp,()=>false);assert.equal(tiles.stats().drawn,0);
});
