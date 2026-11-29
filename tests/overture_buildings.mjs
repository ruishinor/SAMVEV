import {test} from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {BuildingLayers,validateOvertureIndex,decodeBuildingTile} from "../web/js/render/building-tiles.js";
const projection=JSON.parse(await readFile("web/terrain/buildings/n50/index.json","utf8")).projection;
for(const pilot of ["aurland","oslo-lillestrom"])test("Overture "+pilot,async()=>{
 const root="web/terrain/buildings/overture/"+pilot+"/",doc=validateOvertureIndex(JSON.parse(await readFile(root+"index.json","utf8")),projection,pilot);
 let n=0,max=0;const ids=new Set();
 for(const t of doc.tiles){const b=await readFile(root+t.path),d=await decodeBuildingTile(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),t,doc);
  n+=d.features.length;max=Math.max(max,d.byteLength);
  for(const f of d.features){assert.equal(f.provider,"overture");assert.equal(f.representation,"mapped-footprint");ids.add(f.id);}
 }
 assert.equal(n,doc.tileFragments["building-area"]);assert.equal(ids.size,doc.uniqueSourceParts["building-area"]);assert.ok(max<64*1024*1024,"Single tile exceeds cache budget");console.log(pilot+" max decoded accounting bytes "+max);
});

test("Oslo replaces overlapping buildings and retains N50 in gaps and missing tiles", () => {
  const layers = new BuildingLayers(projection);
  const oslo = layers.overtureOslo;
  const keys = ["0-155-373", "0-156-373", "0-157-373"];
  for (const key of keys) {
    layers.n50.wanted.add(key);
    oslo.wanted.add(key);
  }
  for (const x of [596, 600, 604]) {
    const index = (x - 596) / 4;
    const key = keys[index];
    const polygon = { id:"n50-"+x, kind:"building-area", bounds:[x,1433,x+.02,1433.02],
      rings:[new Float64Array([x,1433,x+.02,1433,x+.02,1433.02,x,1433.02,x,1433])] };
    const gap = { ...polygon, id:"n50-gap", bounds:[x+.04,1433,x+.06,1433.02],
      rings:[new Float64Array([x+.04,1433,x+.06,1433,x+.06,1433.02,x+.04,1433.02,x+.04,1433])] };
    layers.n50.cache.set(key, {data:{features:index===0?[polygon,gap]:[polygon]}});
    if (index === 0) oslo.cache.set(key, {data:{features:[{...polygon,id:"overture-"+x}]}});
    if (index === 1) oslo.cache.set(key, {data:{features:[]}});
  }
  const ctx = {save(){},restore(){},beginPath(){},moveTo(){},lineTo(){},closePath(){},fill(){}};
  const vp = {widthKm:2,s:720,x0:595,x1:606,y0:1432,y1:1434,surfaceY:(_,y)=>y,terrainLandAt:()=>true};
  layers.overtureOsloEnabled = true;
  layers.draw(ctx, vp);
  assert.deepEqual(layers.n50.rendered.map(f=>f.id), ["n50-gap", "n50-600", "n50-604"]);
  assert.equal(layers.hit(596.01,1433.01,720).id, "overture-596");
  layers.draw(ctx, {...vp,widthKm:3});
  assert.equal(layers.hit(596.01,1433.01,480).id, "n50-596");
});
