import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import {validateEconomicIndex,decodeEconomicTile} from "../web/js/render/economic-areas.js";
const root=new URL("../web/terrain/economic-areas/",import.meta.url);
const projection=JSON.parse(readFileSync(new URL("../web/terrain/index.json",import.meta.url))).projection;
test("economic source assets preserve hashes, classes and source identities",async()=>{
 const i=validateEconomicIndex(JSON.parse(readFileSync(new URL("index.json",root))),projection);
 const kinds=new Set();let bytes=0,bergenBytes=0;
 for(const t of i.tiles){const b=readFileSync(new URL(t.path,root));bytes+=b.length;
  if(t.pilot==="bergen")bergenBytes+=b.length;
  assert.equal(createHash("sha256").update(b).digest("hex"),t.sha256);
  const d=await decodeEconomicTile(Uint8Array.from(b).buffer,t,i);assert.equal(d.vertices,t.vertices);
  for(const f of d.features)kinds.add(f.kind);}
 assert.equal(bytes-bergenBytes,169287);assert.equal(bergenBytes,23978);assert.equal(kinds.size,5);
});
