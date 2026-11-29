import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { gzipSync } from "node:zlib";
import { BuildingTiles, boundedGunzip, validateBuildingIndex, decodeBuildingTile } from "../web/js/render/building-tiles.js";

const root=new URL("../web/terrain/buildings/n50/",import.meta.url);
const projection=JSON.parse(readFileSync(new URL("../web/terrain/index.json",import.meta.url))).projection;
const index=validateBuildingIndex(JSON.parse(readFileSync(new URL("index.json",root))),projection);
const bytes=b=>Uint8Array.from(b).buffer;
test("all 48 W04 building-only payloads decode and preserve building roles and IDs",async()=>{
  const ids=new Map();
  for(const t of index.tiles){
    const d=await decodeBuildingTile(bytes(readFileSync(new URL(t.path,root))),t,index);
    for(const f of d.features){
      if(!ids.has(f.kind))ids.set(f.kind,new Set());
      ids.get(f.kind).add(f.id);
      assert.ok(f.bounds[0]>=t.x*3.84-1e-6&&f.bounds[2]<=(t.x+1)*3.84+1e-6);
      assert.ok(f.bounds[1]>=t.y*3.84-1e-6&&f.bounds[3]<=(t.y+1)*3.84+1e-6);
    }
  }
  assert.deepEqual(Object.fromEntries([...ids].map(([k,s])=>[k,s.size])),{"building-area":5384,"building-point":6711,"roof-edge":5500});
});
test("oversized gzip is rejected before joining output",async()=>{
  await assert.rejects(boundedGunzip(bytes(gzipSync(Buffer.alloc(65536))),1024),/Oversized/);
});
test("mapped points and polygons draw separately, holes and missing tiles retain fallback",()=>{
  const tiles=new BuildingTiles(projection);
  tiles.index=index;
  const area={id:"area",kind:"building-area",bounds:[600,1430,600.1,1430.1],rings:[new Float64Array([600,1430,600.1,1430,600.1,1430.1,600,1430.1,600,1430]),new Float64Array([600.04,1430.04,600.06,1430.04,600.06,1430.06,600.04,1430.06,600.04,1430.04])]};
  const point={id:"point",kind:"building-point",bounds:[600.05,1430.05,600.05,1430.05],rings:[new Float64Array([600.05,1430.05])]};
  const edge={id:"edge",kind:"roof-edge",bounds:area.bounds,rings:area.rings};
  const key="0-156-372";
  tiles.wanted.add(key);tiles.cache.set(key,{key,bytes:1,data:{features:[area,point,edge],vertices:11,byteLength:1}});
  const ctx={save(){},restore(){},beginPath(){},moveTo(){},lineTo(){},closePath(){},fill(){},arc(){}};
  const vp={widthKm:2,s:720,x0:599,y0:1429,x1:601,y1:1431,surfaceY:(x,y)=>y,terrainLandAt:()=>true};
  tiles.draw(ctx,vp);
  assert.equal(tiles.stats().drawn,2);
  assert.equal(tiles.hit(600.02,1430.02,720).id,"area");
  assert.equal(tiles.hit(600.05,1430.05,720).id,"point");
  assert.equal(tiles.overlapsLegacy(600.02,1430.02,0.001),true);
  assert.equal(tiles.overlapsLegacy(601,1431,0.001),false);
  tiles.wanted.clear();tiles.draw(ctx,vp);
  assert.equal(tiles.hit(600.02,1430.02,720),null);
  assert.equal(tiles.overlapsLegacy(600.02,1430.02,0.001),false);
});
