// The Lillestrøm pilot uses these 16 level-zero tiles from the Oslo–Lillestrøm source grid.
export const DETAIL_SPAN_KM = 3.84;
const LILLESTROM_BOUNDS_KM = [606.72, 1424.64, 622.08, 1440];

function inLillestromGrid(x, y) {
  return x >= 158 && x <= 161 && y >= 371 && y <= 374;
}

export function viewIntersectsLillestrom(vp, pitch) {
  const [west, north, east, south] = LILLESTROM_BOUNDS_KM;
  return vp.x1 >= west && vp.x0 <= east && vp.y0 - 0.2 <= south &&
    vp.y1 + 4 * Math.tan(pitch * Math.PI / 180) >= north;
}

export function validateLillestromIndex(doc, projection, {source, licence, maxFeatures, maxBytes}) {
  if (doc?.version !== 1 || doc.pilot !== "lillestrom" || doc.source !== source || doc.licence !== licence ||
      doc.tileSpanKm !== DETAIL_SPAN_KM || JSON.stringify(doc.projection) !== JSON.stringify(projection) ||
      JSON.stringify(doc.boundsMapKm) !== JSON.stringify(LILLESTROM_BOUNDS_KM) ||
      !Array.isArray(doc.tiles) || doc.tiles.length !== 16) throw Error("Invalid Lillestrøm tile index");
  const keys = new Set();
  for (const t of doc.tiles) {
    if (!Number.isInteger(t.x) || !Number.isInteger(t.y) || !inLillestromGrid(t.x, t.y) ||
        t.level !== 0 || t.key !== `0-${t.x}-${t.y}` || keys.has(t.key) ||
        !Number.isInteger(t.features) || t.features < 0 || t.features > maxFeatures ||
        !Number.isInteger(t.bytes) || t.bytes < 20 || t.bytes > maxBytes ||
        !/^[a-f0-9]{64}$/.test(t.sha256) || t.path !== `tiles/${t.key}-${t.sha256.slice(0, 12)}.bin`)
      throw Error("Invalid Lillestrøm tile descriptor");
    keys.add(t.key);
  }
  return doc;
}

export async function boundedGunzip(buffer, cap = 8 * 1024 * 1024) {
  const reader = new Blob([buffer]).stream().pipeThrough(new DecompressionStream("gzip")).getReader();
  const chunks = [];
  let size = 0;
  try {
    for (;;) {
      const {value, done} = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > cap) throw Error("Oversized detail tile");
      chunks.push(value);
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
  const raw = new Uint8Array(size);
  let pos = 0;
  for (const chunk of chunks) {
    raw.set(chunk, pos);
    pos += chunk.byteLength;
  }
  return raw;
}

export async function readDetailTile(buffer, tile, maxRaw) {
  if (buffer.byteLength !== tile.bytes) throw Error("Incomplete detail tile");
  const raw = await boundedGunzip(buffer, maxRaw);
  const doc = JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(raw));
  if (doc.version !== 1 || doc.key !== tile.key || !Array.isArray(doc.features) || doc.features.length !== tile.features)
    throw Error("Invalid detail tile payload");
  return {features: doc.features, rawBytes: raw.byteLength};
}

export function detailPaths(geometry, tile, projection) {
  const polygon = geometry.type === "Polygon";
  const point = geometry.type === "Point";
  const paths = polygon ? geometry.coordinates : point ? [[geometry.coordinates]] : [geometry.coordinates];
  if (!Array.isArray(paths) || !paths.length) throw Error("Missing detail coordinates");
  const bounds = [Infinity, Infinity, -Infinity, -Infinity];
  const x0 = tile.x * DETAIL_SPAN_KM - 1e-6, x1 = (tile.x + 1) * DETAIL_SPAN_KM + 1e-6;
  const y0 = tile.y * DETAIL_SPAN_KM - 1e-6, y1 = (tile.y + 1) * DETAIL_SPAN_KM + 1e-6;
  let vertices = 0;
  const rings = paths.map(path => {
    if (!Array.isArray(path) || path.length < (polygon ? 4 : point ? 1 : 2))
      throw Error("Incomplete detail geometry");
    const out = new Float64Array(path.length * 2);
    for (let i = 0; i < path.length; i++) {
      const xy = path[i];
      if (!Array.isArray(xy) || xy.length !== 2 || !Number.isFinite(xy[0]) || !Number.isFinite(xy[1]))
        throw Error("Invalid detail coordinate");
      const x = xy[0] / 1000 - projection.x0_km, y = projection.y1_km - xy[1] / 1000;
      if (x < x0 || x > x1 || y < y0 || y > y1) throw Error("Detail geometry outside tile");
      out[2*i] = x;
      out[2*i+1] = y;
      bounds[0] = Math.min(bounds[0], x);
      bounds[1] = Math.min(bounds[1], y);
      bounds[2] = Math.max(bounds[2], x);
      bounds[3] = Math.max(bounds[3], y);
    }
    if (polygon && (out[0] !== out[out.length-2] || out[1] !== out[out.length-1]))
      throw Error("Unclosed detail ring");
    vertices += path.length;
    return out;
  });
  return {rings, bounds, vertices};
}
