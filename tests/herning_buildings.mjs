import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { validateHerningIndex, decodeBuildingTile, HerningBuildingTiles } from "../web/js/render/building-tiles.js";
const root=new URL("../web/terrain/buildings/osm/herning/",import.meta.url);
const projection=JSON.parse(readFileSync(new URL("../web/terrain/index.json",import.meta.url))).projection;
const index=validateHerningIndex(JSON.parse(readFileSync(new URL("index.json",root))),projection);
test("OSM tile outlines decode in the same map frame but retain their source identity",async()=>{
  const ids=new Set();
  for(const t of index.tiles){
    const d=await decodeBuildingTile(Uint8Array.from(readFileSync(new URL(t.path,root))).buffer,t,index);
    for(const f of d.features){
      assert.equal(f.provider,"osm");assert.equal(f.representation,"mapped-outline");
      assert.ok(f.id.startsWith("osm:"));ids.add(f.id);
    }
  }
  assert.equal(ids.size,27649);
});
test("Herning database stays inactive outside the pilot and at broad zoom",()=>{
  const tiles=new HerningBuildingTiles(projection,()=>{}, {fetcher:()=>{throw Error("Unexpected fetch")}});
  tiles.update({x0:590,x1:600,y0:1420,y1:1430,widthKm:2,s:720});
  tiles.update({x0:453,x1:469,y0:1835,y1:1851,widthKm:10,s:144});
  assert.equal(tiles.started,false);
});
