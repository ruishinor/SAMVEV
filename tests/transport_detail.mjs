import {test} from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {validateTransportIndex,decodeTransportTile,transportStyle} from "../web/js/render/transport-tiles.js";
const p=JSON.parse(await readFile("web/terrain/buildings/n50/index.json","utf8")).projection;
for(const provider of ["n50","osm","nvdb-oslo","nvdb-aurland"])test(provider+" actual transport tiles",async()=>{
 const root="web/terrain/transport/"+provider+"/";
 const doc=validateTransportIndex(JSON.parse(await readFile(root+"index.json","utf8")),p,provider);
 let n=0;
 for(const t of doc.tiles){const b=await readFile(root+t.path),f=await decodeTransportTile(b.buffer.slice(b.byteOffset,b.byteOffset+b.byteLength),t,doc);n+=f.features.length;}
 assert.equal(n,Object.values(doc.tileFragments).reduce((a,b)=>a+b,0));
 assert.throws(()=>validateTransportIndex({...doc,replacementCoverage:true},p,provider));
});
test("source semantics and scale",()=>{
 const on={roads:true,rail:true,hubs:true};
 const path={provider:"osm",kind:"road-or-path",attrs:{highway:"path"}};
 assert.equal(transportStyle(path,10,on),null);assert.ok(transportStyle(path,2,on));
 const tunnel={provider:"n50",kind:"road",medium:"underground",attrs:{vegkategori:"E"}};
 assert.equal(transportStyle(tunnel,10,on),null);assert.ok(transportStyle(tunnel,2,on).under);
 assert.equal(transportStyle(path,2,{...on,roads:false}),null);
});
