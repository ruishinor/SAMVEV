import { TerrainTiles } from "./elevation-tiles.js";

const SPAN_KM = 3.84;
const CELLS = 384;
const SAMPLES = CELLS * CELLS;
const LIMITS = Object.freeze({ entries: 40, bytes: 8 * 1024 * 1024, requests: 4 });
const WATER_NAMES = [null, null, "sea", "lake", "reservoir", "river", "water", "water"];
export const waterType = code => WATER_NAMES[code] ?? null;
// Internal atlas code. Published N50 tile codes stay in the range 0–6.
export const WORLD_COVER_WATER_CODE = 7;
const LAND_COVER_CODES = new Set([10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100, 255]);
export const LAND_COVER_NODATA = 255;

export function atlasValueAt(atlas, x, y) {
  if (!atlas || !Number.isFinite(x) || !Number.isFinite(y)) return 0;
  const col = Math.floor(x * 100 + 1e-8) - atlas.col0;
  const row = Math.floor(y * 100 + 1e-8) - atlas.row0;
  return col >= 0 && col < atlas.cols && row >= 0 && row < atlas.rows ? atlas.values[row * atlas.cols + col] : 0;
}

export function validateSurfaceIndex(doc, projection) {
  if (doc?.version !== 1 || doc.tileSpanKm !== SPAN_KM || doc.samples !== CELLS || doc.spacingM !== 10 ||
      JSON.stringify(doc.projection) !== JSON.stringify(projection) || !Array.isArray(doc.tiles) ||
      doc.tiles.length > 256 || typeof doc.source !== "string") throw new Error("Unsupported surface tile index");
  const seen = new Set();
  for (const { x, y, level, key, bytes, path, sha256 } of doc.tiles) {
    if (!Number.isInteger(x) || !Number.isInteger(y) || x < 0 || y < 0 || x > 1000 || y > 1000 || level !== 0 ||
        key !== `0-${x}-${y}` || seen.has(key) || !Number.isInteger(bytes) || bytes < 11 || bytes > 1024 * 1024 ||
        !/^[0-9a-f]{64}$/.test(sha256) || path !== `tiles/${x}-${y}-${sha256.slice(0, 12)}.bin`) {
      throw new Error("Invalid surface tile record");
    }
    seen.add(key);
  }
  return doc;
}

export function decodeSurfaceTile(buffer, descriptor, magic, validCode, withLines = false) {
  const view = new DataView(buffer);
  if (buffer.byteLength !== descriptor.bytes || buffer.byteLength < 11 || view.getUint32(0) !== magic) {
    throw new Error("Invalid surface tile header");
  }
  const rasterEnd = view.getUint32(4, true) + 8;
  if (rasterEnd > buffer.byteLength || (rasterEnd - 8) % 3) throw new Error("Invalid surface tile grid");
  const values = new Uint8Array(SAMPLES);
  let count = 0;
  let complete = true;
  for (let i = 8; i < rasterEnd; i += 3) {
    const run = view.getUint16(i, true), code = view.getUint8(i + 2);
    if (!run || count + run > SAMPLES || !validCode(code)) throw new Error("Invalid surface tile samples");
    if (code === LAND_COVER_NODATA) complete = false;
    values.fill(code, count, count + run);
    count += run;
  }
  if (count !== SAMPLES || (!withLines && rasterEnd !== buffer.byteLength)) throw new Error("Incomplete surface tile grid");
  const lines = [];
  let lineBytes = 0;
  for (let i = rasterEnd; i < buffer.byteLength;) {
    if (i + 2 > buffer.byteLength) throw new Error("Incomplete waterway");
    const n = view.getUint16(i, true);
    i += 2;
    if (n < 2 || i + n * 4 > buffer.byteLength) throw new Error("Invalid waterway geometry");
    const line = new Uint16Array(n * 2);
    for (let k = 0; k < line.length; k++, i += 2) {
      line[k] = view.getUint16(i, true);
      if (line[k] > 38400) throw new Error("Waterway outside its tile");
    }
    lines.push(line);
    lineBytes += line.byteLength;
  }
  return { values, lines, complete, byteLength: values.byteLength + lineBytes };
}

const WATER = {
  root: "terrain/water/",
  validate: validateSurfaceIndex,
  levelForWidth: width => width <= 10 ? 0 : -1,
  spacingM: [10],
  fallbackMessage: "Detailed water could not load. Showing the existing map.",
  decode: (buffer, descriptor) => decodeSurfaceTile(buffer, descriptor, 0x4e435731, code => code <= 6, true),
};

export const LAND_COVER = {
  root: "terrain/landcover/",
  validate(doc, projection) {
    validateSurfaceIndex(doc, projection);
    if (doc.source !== "ESA WorldCover 2021 v200" || doc.year !== 2021 || doc.nodata !== LAND_COVER_NODATA ||
        doc.tiles.some(tile => tile.usePermanentWater !== undefined && tile.usePermanentWater !== true) ||
        [...LAND_COVER_CODES].some(code => code !== LAND_COVER_NODATA && typeof doc.classes?.[code] !== "string")) {
      throw new Error("Invalid WorldCover source metadata");
    }
    return doc;
  },
  levelForWidth: WATER.levelForWidth,
  spacingM: WATER.spacingM,
  fallbackMessage: "Detailed land cover could not load. Showing the existing map.",
  async decode(buffer, descriptor) {
    if (buffer.byteLength !== descriptor.bytes) throw new Error("Incomplete WorldCover tile");
    const stream = new Blob([buffer]).stream().pipeThrough(new DecompressionStream("gzip"));
    // RLE has at most one three-byte run per cell. Never accumulate output past that bound.
    const reader = stream.getReader();
    const output = new Uint8Array(8 + SAMPLES * 3);
    let length = 0;
    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        if (value.byteLength > output.length - length) throw new Error("Oversized WorldCover grid");
        output.set(value, length);
        length += value.byteLength;
      }
    } catch (error) {
      await reader.cancel().catch(() => {});
      throw error;
    } finally {
      reader.releaseLock();
    }
    return decodeSurfaceTile(output.buffer.slice(0, length), { bytes: length }, 0x4e434c31, code => LAND_COVER_CODES.has(code));
  },
};

function buildAtlas(tiles, key, classify) {
  const x0 = Math.min(...tiles.map(t => t.x)), y0 = Math.min(...tiles.map(t => t.y));
  const cols = (Math.max(...tiles.map(t => t.x)) - x0 + 1) * CELLS;
  const rows = (Math.max(...tiles.map(t => t.y)) - y0 + 1) * CELLS;
  const values = new Uint8Array(cols * rows);
  for (const tile of tiles) for (let row = 0; row < CELLS; row++) {
    const from = row * CELLS;
    const to = ((tile.y - y0) * CELLS + row) * cols + (tile.x - x0) * CELLS;
    const source = tile.data.values.subarray(from, from + CELLS);
    if (classify) {
      for (let col = 0; col < CELLS; col++) values[to + col] = classify(source[col]);
    } else {
      values.set(source, to);
    }
  }
  return { key, col0: x0 * CELLS, row0: y0 * CELLS, cols, rows, values, tiles };
}

export function combineWaterAtlases(official, fallback) {
  if (!official || !fallback) return official ?? fallback;
  const col0 = Math.min(official.col0, fallback.col0), row0 = Math.min(official.row0, fallback.row0);
  const cols = Math.max(official.col0 + official.cols, fallback.col0 + fallback.cols) - col0;
  const rows = Math.max(official.row0 + official.rows, fallback.row0 + fallback.rows) - row0;
  const values = new Uint8Array(cols * rows);
  for (const atlas of [fallback, official]) for (let row = 0; row < atlas.rows; row++) {
    const from = row * atlas.cols;
    const to = (atlas.row0 - row0 + row) * cols + atlas.col0 - col0;
    for (let col = 0; col < atlas.cols; col++) {
      const code = atlas.values[from + col];
      if (code) values[to + col] = code;
    }
  }
  return { key: `${official.key}|${fallback.key}`, col0, row0, cols, rows, values };
}

export class SurfaceTiles extends TerrainTiles {
  constructor(projection, onChange, format = WATER, options = {}) {
    super(projection, onChange, format, { limits: LIMITS, ...options });
  }

  activeTiles() {
    return [...this.wanted].map(key => this.cache.get(key)).filter(Boolean);
  }

  valueAt(x, y) {
    if (!Number.isFinite(x) || !Number.isFinite(y)) return 0;
    // Round arithmetic noise at the common tile edges before selecting a sample.
    const col = Math.floor(x * 100 + 1e-8), row = Math.floor(y * 100 + 1e-8);
    const tx = Math.floor(col / CELLS), ty = Math.floor(row / CELLS);
    const key = `0-${tx}-${ty}`;
    const tile = this.wanted.has(key) && this.cache.get(key);
    return tile ? tile.data.values[(row - ty * CELLS) * CELLS + col - tx * CELLS] : 0;
  }

  atlas() {
    const tiles = this.activeTiles();
    const key = tiles.map(t => t.key).sort().join(",");
    if (this.currentAtlas?.key === key) return this.currentAtlas;
    if (!tiles.length) return this.currentAtlas = null;
    return this.currentAtlas = buildAtlas(tiles, key);
  }

  permanentWaterAtlas() {
    const tiles = this.activeTiles().filter(tile => this.descriptors.get(tile.key).usePermanentWater);
    if (!tiles.length) return this.currentPermanentWater = null;
    const key = "worldcover-water:" + tiles.map(t => t.key).sort().join(",");
    if (this.currentPermanentWater?.key === key) return this.currentPermanentWater;
    // Class 80 has no sea/lake distinction. Preserve missing cells for the fallback map.
    const atlas = buildAtlas(tiles, key, code => {
      if (code === 80) return WORLD_COVER_WATER_CODE;
      return code === LAND_COVER_NODATA ? 0 : 1;
    });
    return this.currentPermanentWater = { ...atlas, source: "esa-worldcover" };
  }

  drawWaterways(ctx, vp) {
    ctx.save();
    ctx.beginPath();
    const maxStep = Math.max(0.01, 3 / vp.s);
    for (const tile of this.activeTiles()) {
      const x0 = tile.x * SPAN_KM, y0 = tile.y * SPAN_KM;
      for (const line of tile.data.lines) {
        let continuous = false;
        for (let k = 2; k < line.length; k += 2) {
          const ax = x0 + line[k - 2] / 10000, ay = y0 + line[k - 1] / 10000;
          const bx = x0 + line[k] / 10000, by = y0 + line[k + 1] / 10000;
          if (Math.max(ax, bx) < vp.x0 || Math.min(ax, bx) > vp.x1 ||
              Math.max(ay, by) < vp.y0 - 0.2 || Math.min(ay, by) > vp.y1 + 4) {
            continuous = false;
            continue;
          }
          if (!continuous) ctx.moveTo(ax, vp.surfaceY(ax, ay));
          const steps = Math.max(1, Math.ceil(Math.hypot(bx - ax, by - ay) / maxStep));
          for (let j = 1; j <= steps; j++) {
            const x = ax + (bx - ax) * j / steps, y = ay + (by - ay) * j / steps;
            ctx.lineTo(x, vp.surfaceY(x, y));
          }
          continuous = true;
        }
      }
    }
    ctx.strokeStyle = "#548899";
    ctx.lineWidth = 1.15 / vp.s;
    ctx.lineJoin = "round";
    ctx.lineCap = "round";
    ctx.stroke();
    ctx.restore();
  }

  dispose() {
    super.dispose();
    this.currentAtlas = null;
    this.currentPermanentWater = null;
  }

  stats() {
    const active = this.activeTiles();
    return { ...super.stats(), active: active.length, viewportBytes: active.reduce((sum, t) => sum + t.bytes, 0),
      atlasBytes: this.currentAtlas?.values.byteLength ?? 0 };
  }
}

// The existing ground artwork remains visible between the detailed tiles and through any missing pixels.
export function clipOutsideLandCover(ctx, atlas, bounds) {
  const { x0, y0, x1, y1 } = bounds;
  const path = new Path2D();
  path.rect(x0, y0, x1 - x0, y1 - y0);
  for (const tile of atlas.tiles) {
    const x = tile.x * SPAN_KM, y = tile.y * SPAN_KM;
    if (tile.data.complete) {
      path.rect(x, y, SPAN_KM, SPAN_KM);
      continue;
    }
    for (let row = 0; row < CELLS; row++) {
      let start = 0;
      for (let col = 0; col <= CELLS; col++) {
        if (col < CELLS && tile.data.values[row * CELLS + col] !== LAND_COVER_NODATA) continue;
        if (col > start) path.rect(x + start / 100, y + row / 100, (col - start) / 100, 0.01);
        start = col + 1;
      }
    }
  }
  ctx.clip(path, "evenodd");
}
