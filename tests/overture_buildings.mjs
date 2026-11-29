import {test} from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {validateOvertureIndex,decodeBuildingTile} from "../web/js/render/building-tiles.js";
const projection=JSON.parse(await readFile("web/terrain/buildings/n50/index.json","utf8")).projection;
for(const pilot of ["aurland","oslo-lillestrom"])test("Overture "+pilot,async()=>{
 const root="web/terrain/buildings/overture/"+pilot+"/",doc=validateOvertureIndex(JSON.parse(await readFile(root+"index.json","utf8")),projection,pilot);
 let n=0,max=0;const ids=new Set();
 for(const t of doc.tiles){const b=await readFile(root+t.path),d=await decodeBuildingTile(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),t,doc);
  n+=d.features.length;max=Math.max(max,d.byteLength);
  for(const f of d.features){assert.equal(f.provider,"overture");assert.equal(f.representation,"mapped-outline");ids.add(f.id);}
 }
 assert.equal(n,doc.tileFragments["building-area"]);assert.equal(ids.size,doc.uniqueSourceParts["building-area"]);assert.ok(max<64*1024*1024,"Single tile exceeds cache budget");console.log(pilot+" max decoded accounting bytes "+max);
});
