import test from "node:test";
import assert from "node:assert/strict";
import { createHash } from "node:crypto";
import { gzipSync } from "node:zlib";
import { WebGLTerrainRenderer } from "../web/js/render/webgl-terrain.js";
import { readFileSync } from "node:fs";
import { Camera } from "../web/js/camera.js";
import { parseHash, formatHash } from "../web/js/app/urlstate.js";
import { ElevationTiles, validateTerrainIndex, decodeElevation, triangleHeight } from "../web/js/render/elevation-tiles.js";
import { buildSurfaceMesh, sampleMesh, surfaceHeight, intersectSurface, MAX_SURFACE_VERTICES } from "../web/js/render/terrain-surface.js";
import { LAND_COVER, SurfaceTiles, atlasValueAt, decodeSurfaceTile, validateSurfaceIndex } from "../web/js/render/surface-tiles.js";
import {
  SURFACE_LOD, createSurfaceContract, legacySettlementRadiusKm, physicalLodForWidth, terrainLevelForWidth,
  legacySettlementPosition, canPlaceLegacySettlement,
} from "../web/js/render/surface-contract.js";

const root = new URL("../web/terrain/", import.meta.url);
const doc = JSON.parse(readFileSync(new URL("index.json", root)));
const projection = JSON.parse(readFileSync(new URL("../web/data/world.json", import.meta.url))).projection;
const bytes = t => { const b = readFileSync(new URL(t.path, root)); return b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength); };

test("N50 tiles reproduce classified coverage and sample the same pixels across tile edges", () => {
  const water = new URL("water/", root);
  const index = validateSurfaceIndex(JSON.parse(readFileSync(new URL("index.json", water))), projection);
  const field = new SurfaceTiles(projection);
  for (const tile of index.tiles) {
    const raw = readFileSync(new URL(tile.path, water));
    assert.equal(createHash("sha256").update(raw).digest("hex"), tile.sha256);
    const data = decodeSurfaceTile(Uint8Array.from(raw).buffer, tile, 0x4e435731, code => code <= 6, true);
    field.cache.set(tile.key, { ...tile, data });
  }
  for (const region of index.regions) {
    const [x0, y0, x1, y1] = region.bounds.map(km => Math.round(km / 3.84));
    const tiles = [...field.cache.values()].filter(t => t.x >= x0 && t.x < x1 && t.y >= y0 && t.y < y1);
    const counts = new Map();
    for (const tile of tiles) for (const code of tile.data.values) {
      const label = index.classes[code];
      counts.set(label, (counts.get(label) ?? 0) + 1);
    }
    assert.deepEqual(Object.fromEntries(counts), region.cells);
    field.wanted = new Set(tiles.map(t => t.key));
    const atlas = field.atlas();
    assert.equal(atlas, field.atlas());
    for (const tile of tiles) {
      const boundary = (tile.x + 1) * 3.84;
      const y = tile.y * 3.84 + 1.265;
      for (const x of [boundary - 0.005, boundary, boundary + 0.005]) {
        assert.equal(atlasValueAt(atlas, x, y), field.valueAt(x, y));
      }
    }
  }
  assert.throws(() => decodeSurfaceTile(new ArrayBuffer(8), index.tiles[0], 0x4e435731, code => code <= 6));
});

test("WorldCover tiles retain the validated 2021 class counts and nodata", async () => {
  const cover = new URL("landcover/", root);
  const index = LAND_COVER.validate(JSON.parse(readFileSync(new URL("index.json", cover))), projection);
  for (const region of index.regions) {
    const [x0, y0, x1, y1] = region.bounds.map(km => Math.round(km / 3.84));
    const tiles = index.tiles.filter(t => t.x >= x0 && t.x < x1 && t.y >= y0 && t.y < y1);
    const counts = new Map();
    for (const tile of tiles) {
      const raw = readFileSync(new URL(tile.path, cover));
      assert.equal(createHash("sha256").update(raw).digest("hex"), tile.sha256);
      const data = await LAND_COVER.decode(Uint8Array.from(raw).buffer, tile);
      for (const code of data.values) counts.set(code, (counts.get(code) ?? 0) + 1);
    }
    assert.deepEqual(Object.fromEntries(counts), region.classCounts);
    const report = JSON.parse(readFileSync(new URL(`../../data/prepared/d05/${region.id}/validation.json`, root)));
    assert.equal(region.sourceSha256, report.sha256);
    if (report.nodataPixels) counts.delete(255);
    assert.deepEqual(Object.fromEntries(counts), report.classCounts);
  }
});
test("WorldCover decompression rejects output beyond the maximum RLE size", async () => {
  const compressed = Uint8Array.from(gzipSync(Buffer.alloc(8 + 384 * 384 * 3 + 1))).buffer;
  await assert.rejects(LAND_COVER.decode(compressed, { bytes: compressed.byteLength }), /Oversized WorldCover grid/);
});

test("real N50 and WorldCover disagreements retain source observations and effective material", async () => {
  const water = new URL("water/", root), cover = new URL("landcover/", root);
  const w = JSON.parse(readFileSync(new URL("index.json", water)));
  const c = JSON.parse(readFileSync(new URL("index.json", cover)));
  const found = new Set();
  for (const t of w.tiles) {
    const other = c.tiles.find(tile => tile.key === t.key);
    if (!other) continue;
    const a = decodeSurfaceTile(Uint8Array.from(readFileSync(new URL(t.path, water))).buffer, t, 0x4e435731, code => code <= 6, true);
    const b = await LAND_COVER.decode(Uint8Array.from(readFileSync(new URL(other.path, cover))).buffer, other);
    for (const [label, predicate] of [
      ["land", (n, v) => n === 1 && v === 80],
      ["water", (n, v) => n >= 2 && v !== 80 && v !== 255],
    ]) {
      if (found.has(label)) continue;
      const i = a.values.findIndex((n, j) => predicate(n, b.values[j]));
      if (i < 0) continue;
      const x = t.x * 3.84 + (i % 384 + 0.5) / 100;
      const y = t.y * 3.84 + (Math.floor(i / 384) + 0.5) / 100;
      const atlas = values => ({ col0: t.x * 384, row0: t.y * 384, cols: 384, rows: 384, values });
      const renderer = Object.create(WebGLTerrainRenderer.prototype);
      Object.assign(renderer, {
        world: { grid: { cellAt: () => 0, R: 6 }, raw: { width: 10000, height: 10000 }, water: [1] },
        materialAt: () => ({ rasterAt: () => false }),
        waterAtlas: atlas(a.values), landCoverAtlas: atlas(b.values), landCoverTiles: { index: c },
      });
      const sample = renderer.surfaceAt(x, y);
      assert.equal(sample.kind, label);
      assert.equal(sample.classificationSource, "kartverket-n50");
      assert.equal(sample.coverObservation.code, b.values[i]);
      assert.equal(sample.material, label === "water" ? "n50-water" : "hex-color");
      assert.equal(sample.landCover, null);
      found.add(label);
    }
    if (found.size === 2) break;
  }
  assert.equal(found.size, 2);
});

function loaded() {
  const field = new ElevationTiles(projection, null);
  field.index = doc; field.descriptors = new Map(doc.tiles.map(t => [t.key, t])); field.level = 2;
  for (const t of doc.tiles) field.cache.set(t.key, { ...t, data: decodeElevation(bytes(t), t, doc.levels[t.level].samples) });
  field.wanted.add(doc.tiles[0].key);
  return field;
}

test("manifest rejects a foreign projection, paths, duplicate keys and oversized tiles", () => {
  assert.equal(validateTerrainIndex(doc, projection), doc);
  for (const change of [d => d.projection.x0_km++, d => d.tiles[0].path = "../data/world.json",
    d => d.tiles.push(d.tiles[0]), d => d.tiles[0].bytes++]) {
    const bad = structuredClone(doc); change(bad); assert.throws(() => validateTerrainIndex(bad, projection));
  }
  const t = doc.tiles[0]; assert.throws(() => decodeElevation(new ArrayBuffer(2), t, 11));
  const bad = bytes(t); new DataView(bad).setInt16(0, -32768, true);
  assert.throws(() => decodeElevation(bad, t, 11));
});

test("physical surface LOD follows viewport width without inventing sub-30 m detail", () => {
  assert.deepEqual([101, 100, 30, 10, 2, 1].map(physicalLodForWidth), [
    SURFACE_LOD.OVERVIEW, SURFACE_LOD.REGIONAL, SURFACE_LOD.LOCAL,
    SURFACE_LOD.NEIGHBOURHOOD, SURFACE_LOD.CLOSE, SURFACE_LOD.CLOSE,
  ]);
  assert.deepEqual([101, 100, 30, 10, 2, 1].map(terrainLevelForWidth), [-1, 0, 1, 2, 2, 2]);
  const projection = { ...doc.projection };
  const surface = createSurfaceContract({
    projection, widthKm: 2,
    sample: (x, y) => x < 0 ? null : ({ elevationM: x + y, coverage: 1.5, kind: "land",
      normal: [-Math.SQRT1_2, 0, Math.SQRT1_2], elevationResolutionM: 30, meshResolutionM: 60,
      landCover: { classification: "farm", source: "relief-cover", resolutionM: 1000 } }),
    project: (x, y, z) => [x, y, z],
  });
  assert.equal(surface.version, 2);
  assert.equal(surface.horizontalUnit, "km");
  assert.equal(surface.verticalUnit, "m");
  assert.equal(surface.lod, SURFACE_LOD.CLOSE);
  assert.equal(terrainLevelForWidth(0), -1);
  const sample = surface.sample(2, 3);
  assert.deepEqual([sample.x, sample.y, sample.elevationM, sample.coverage, sample.water, sample.slopeDegrees], [2, 3, 5, 1, false, 45]);
  assert.deepEqual([sample.elevationResolutionM, sample.meshResolutionM, sample.landCover.resolutionM], [30, 60, 1000]);
  const missing = surface.sample(-1, 3);
  assert.deepEqual([missing.kind, missing.water, missing.elevationM, missing.normal, missing.landCover], ["unknown", null, null, null, null]);
  assert.deepEqual(surface.project(2, 3), [2, 3, 5]);
  assert.ok(legacySettlementRadiusKm(6, 720) * 720 <= 18);
  assert.ok(legacySettlementRadiusKm(6, 12) * 12 <= 18);
  assert.deepEqual(legacySettlementPosition({ x: 4, y: 7 }, { x: 1, y: 2 }, true), [4, 7]);
  assert.deepEqual(legacySettlementPosition({ x: 4, y: 7 }, { x: 1, y: 2 }), [1, 2]);
  assert.equal(canPlaceLegacySettlement(1, Uint8Array.from([0, 0])), true);
  assert.equal(canPlaceLegacySettlement(1, Uint8Array.from([0, 1])), false);
  assert.equal(canPlaceLegacySettlement(-1, Uint8Array.from([0, 0])), false);
});

test("fine tiles contain additional measured height variation and continuous shared edges", () => {
  const field = loaded(), fallback = () => 100;
  for (const r of doc.regions) {
    const [x0, y0, x1, y1] = r.bounds, x = (x0 + x1) / 2, y = (y0 + y1) / 2 + 0.13;
    assert.ok(Math.abs(field.sample(x - 1e-8, y, fallback) - field.sample(x + 1e-8, y, fallback)) < 0.001);
    const fine = field.sample(x + 0.63, y, fallback);
    field.level = 0; const coarse = field.sample(x + 0.63, y, fallback); field.level = 2;
    assert.notEqual(fine, coarse, r.id);
    // Remove the right-hand fine tile: The fine left edge must meet its parent, without a crack.
    const k = `2-${Math.floor(x / 3.84)}-${Math.floor(y / 3.84)}`;
    const removed = field.cache.get(k); field.cache.delete(k);
    assert.ok(Math.abs(field.sample(x - 1e-8, y, fallback) - field.sample(x + 1e-8, y, fallback)) < 0.001);
    field.cache.set(k, removed);
  }
});

test("tile coverage follows usable samples and falls back when fine tiles are missing", () => {
  const field = loaded(), fallback = () => 137;
  const [x0, y0, x1, y1] = doc.regions[0].bounds, x = (x0 + x1) / 2 + 0.13, y = (y0 + y1) / 2 + 0.17;
  const key = `2-${Math.floor(x / 3.84)}-${Math.floor(y / 3.84)}`;
  const fine = field.cache.get(key);
  field.cache.delete(key);
  const parent = field.sampleAt(x, y, fallback);
  assert.ok(parent.coverage > 0, "coarser parent remains visible");
  assert.equal(parent.elevationResolutionM, 120);
  assert.ok(parent.elevationCoarsestResolutionM >= 120);
  for (const id of [...field.cache.keys()]) field.cache.delete(id);
  assert.deepEqual(field.sampleAt(x, y, fallback), { elevationM: 137, coverage: 0, elevationResolutionM: null, elevationCoarsestResolutionM: null });
  field.cache.set(key, fine);
  assert.ok(field.sampleAt(x, y, fallback).coverage > 0);
  assert.equal(field.sampleAt(x, y, fallback).elevationResolutionM, 30);
});

test("rectangular meshes preserve the source and drawn geometry for surface queries", () => {
  const field = loaded(), b = doc.regions[1].bounds;
  const vp = {x0:b[0]+5,y0:b[1]+5,x1:b[0]+7,y1:b[1]+6.2,s:720};
  const waterLine = (x) => x > b[0] + 6;
  const mesh = buildSurfaceMesh(field, () => 100, vp, 35, 1, (x) => waterLine(x),
    (x) => waterLine(x) ? null : [200, 30, 40]);
  assert.ok(mesh.vertices <= MAX_SURFACE_VERTICES);
  assert.notEqual(mesh.cols, mesh.rows);
  assert.ok(mesh.positions.every(Number.isFinite));
  assert.ok(mesh.land.some(v => v === 0)); assert.ok(mesh.land.some(v => v === 1));
  const coveredVertex = mesh.land.findIndex((v,i) => v === 1 && mesh.heights[i] > 0);
  assert.ok(mesh.colors[coveredVertex*3] > 150, "the existing land-cover colour remains in the detailed mesh");
  const x = vp.x0 + 0.01, y = vp.y0 + 0.01, eps = 0.00001;
  const sample = sampleMesh(mesh, x, y);
  const sx = (surfaceHeight(mesh, x + eps, y) - sample.elevationM) / (eps * 1000);
  const sy = (surfaceHeight(mesh, x, y + eps) - sample.elevationM) / (eps * 1000);
  assert.ok(Math.abs(sample.normal[0] + sx * sample.normal[2]) < 1e-6);
  assert.ok(Math.abs(sample.normal[1] + sy * sample.normal[2]) < 1e-6);
  assert.equal(sample.meshResolutionM, 30);
  const cam = new Camera(2000, 3000); cam.resize(1440, 900); cam.scale = 720; cam.setPitch(35);
  cam.elevationAt = (x, y) => surfaceHeight(mesh, x, y);
  cam.surfaceRay = (x, y, k) => intersectSurface(mesh, x, y, k);
  cam.x = (vp.x0 + vp.x1)/2; cam.y = (vp.y0 + vp.y1)/2;
  for (let sx = 300; sx <= 1100; sx += 200) for (let sy = 100; sy < 800; sy += 100) {
    const world = cam.toWorld(sx, sy), screen = cam.toScreenSurface(...world);
    assert.ok(Math.hypot(screen[0] - sx, screen[1] - sy) < 0.02, `${sx},${sy}`);
  }
});

test("steep and occluded terrain picks the nearest triangle instead of iterating away", () => {
  const mesh = { x0:0, y0:0, x1:1, y1:4, step:1, cols:2, rows:5,
    heights: new Float32Array([0,0, 3000,3000, 0,0, 3000,3000, 0,0]) };
  const hit = intersectSurface(mesh, 0.5, 0.5, 0.001);
  assert.ok(hit > 3 && hit < 4, `Front-most intersection: ${hit}`);
  assert.ok(Math.abs(hit - surfaceHeight(mesh, 0.5, hit)*0.001 - 0.5) < 1e-9);
  const visible = intersectSurface(mesh, 0.5, 0.5, 0.001, (_, y) => y < 3);
  assert.ok(visible > 2 && visible < 3, `First unmasked intersection: ${visible}`);
  assert.equal(intersectSurface(mesh, 0.5, 0.5, 0.001, () => false), null);
  assert.equal(triangleHeight(new Float32Array([0,0, 10,10, 20,20]), 2, 0.5, 1.5), 15);
});

test("close camera URLs preserve sub-metre positions and old links still parse", () => {
  const at = [600.123456, 1400.345678, 11.123456];
  const restored = parseHash(formatHash({at})).at;
  assert.ok(Math.abs(at[0]-restored[0]) < 0.0001 && Math.abs(at[1]-restored[1]) < 0.0001);
  assert.deepEqual(parseHash("#city=NO-0301&at=600,1400,4").at, [600,1400,4]);
});

test("request concurrency, eviction, cancellation and failure retries stay bounded", async () => {
  let active = 0, peak = 0;
  const fetcher = async (url, {signal}) => {
    active++; peak = Math.max(peak, active);
    await new Promise(r => setTimeout(r, 2)); active--;
    if (signal.aborted) throw new Error("Aborted");
    const t = doc.tiles.find(t => url.endsWith(t.path));
    return {ok:true,arrayBuffer:async()=>bytes(t)};
  };
  const field = new ElevationTiles(projection, null, {fetcher, limits:{entries:12,bytes:450000,requests:2}});
  field.index = doc; field.descriptors = new Map(doc.tiles.map(t => [t.key,t]));
  const settled = async () => { for (let i=0;i<300 && field.stats().pending;i++) await new Promise(r=>setTimeout(r,3)); assert.equal(field.stats().pending,0); };
  for (const region of [...doc.regions, ...doc.regions]) {
    const b=region.bounds;
    field.update({x0:b[0]+3,y0:b[1]+3,x1:b[0]+8,y1:b[1]+8,s:720,widthKm:2},24); await settled();
    assert.ok(field.bytes <= 450000); assert.ok(field.cache.size <= 12);
  }
  assert.ok(peak <= 2); assert.ok(field.evictions > 0);
  field.fetcher = async () => { throw new Error("Unavailable"); };
  field.cache.clear(); field.bytes=0;
  const b=doc.regions[0].bounds;
  field.update({x0:b[0]+3,y0:b[1]+3,x1:b[0]+4,y1:b[1]+4,s:720,widthKm:2}); await settled();
  assert.ok(field.failed.size > 0);
  assert.equal(field.sample(b[0]+3.5,b[1]+3.5,()=>123),123);
  field.dispose(); assert.equal(field.bytes,0); assert.equal(field.cache.size,0);
});
