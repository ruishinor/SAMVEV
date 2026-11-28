import { triangleHeight } from "./elevation-tiles.js";

export const MAX_SURFACE_VERTICES = 100000;

export function surfaceHeight(mesh, x, y, heights = mesh?.heights) {
  if (!mesh || x < mesh.x0 || y < mesh.y0 || x > mesh.x1 || y > mesh.y1) return null;
  return triangleHeight(heights, mesh.cols, (x - mesh.x0) / mesh.step, (y - mesh.y0) / mesh.step);
}

export function surfaceNormal(dxM, dyM, stepKm) {
  const x = -dxM / (stepKm * 1000), y = -dyM / (stepKm * 1000);
  const inv = 1 / Math.hypot(x, y, 1);
  return [x * inv, y * inv, inv];
}

export function sampleMesh(mesh, x, y) {
  const elevationM = surfaceHeight(mesh, x, y);
  if (elevationM === null) return null;
  const u = (x - mesh.x0) / mesh.step, v = (y - mesh.y0) / mesh.step;
  const c = Math.min(mesh.cols - 2, Math.floor(u)), r = Math.min(mesh.rows - 2, Math.floor(v));
  const dx = Math.min(1, u - c), dy = Math.min(1, v - r), i = r * mesh.cols + c;
  const a = i + 1, b = i + mesh.cols, end = a + mesh.cols;
  const { heights, spacing } = mesh;
  const upper = dx + dy <= 1;
  const normal = upper ? surfaceNormal(heights[a] - heights[i], heights[b] - heights[i], mesh.step) :
    surfaceNormal(heights[end] - heights[b], heights[end] - heights[a], mesh.step);
  const vertices = [upper ? i : end, a, b];
  const weights = upper ? [1 - dx - dy, dx, dy] : [dx + dy - 1, 1 - dy, 1 - dx];
  let coverage = 0, elevationResolutionM = Infinity, elevationCoarsestResolutionM = 0;
  for (let k = 0; k < weights.length; k++) {
    const j = vertices[k], weight = weights[k];
    coverage += weight * mesh.coverage[j];
    if (weight > 0 && spacing[j]) {
      elevationResolutionM = Math.min(elevationResolutionM, spacing[j]);
      elevationCoarsestResolutionM = Math.max(elevationCoarsestResolutionM, mesh.coarsestSpacing?.[j] || spacing[j]);
    }
  }
  return { elevationM, normal, coverage, elevationResolutionM,
    elevationCoarsestResolutionM: elevationCoarsestResolutionM || null, meshResolutionM: mesh.step * 1000 };
}

// Intersect an orthographic camera ray with the exact triangle strips sent to WebGL.
// Search from the viewer (south/high elevation) so hidden rear slopes cannot win selection.
export function intersectSurface(mesh, x, groundY, heightScale, visible = () => true) {
  if (!mesh || x < mesh.x0 || x > mesh.x1 || !heightScale) return null;
  const u = (x - mesh.x0) / mesh.step, fx = u - Math.floor(u);
  let upper = Math.min(mesh.y1, groundY + 4000 * heightScale);
  const lower = Math.max(mesh.y0, groundY - 200 * heightScale);
  const f = (y) => y - surfaceHeight(mesh, x, y) * heightScale - groundY;
  if (upper < lower) return null;
  let fu = f(upper);
  // A ray crosses each row boundary and then the cell's diagonal, both linear segments.
  for (let row = Math.min(mesh.rows - 2, Math.floor((upper - mesh.y0) / mesh.step)); row >= 0; row--) {
    const base = mesh.y0 + row * mesh.step;
    for (const y of [base + (1 - fx) * mesh.step, base]) {
      const next = Math.max(lower, y);
      if (next >= upper) continue;
      const fl = f(next);
      if ((fu >= 0 && fl <= 0) || (fu <= 0 && fl >= 0)) {
        const hit = upper + (next - upper) * fu / (fu - fl || 1);
        if (visible(x, hit)) return hit;
      }
      upper = next; fu = fl;
      if (next <= lower) return null;
    }
  }
  return null;
}

function detailLighting(heights, coverage, cols, rows, step, exaggeration) {
  const shades = new Float32Array(heights.length).fill(1);
  const radius = Math.round(0.5 / step);
  if (radius <= 1) return shades;
  const light = (gx, gy) => Math.max(0, (0.45 * gx + 0.55 * gy + 0.704) / Math.hypot(gx, gy, 1));
  const scale = exaggeration / (step * 1000);
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
    const i = r * cols + c;
    if (!coverage[i]) continue;
    const west = Math.min(c, radius), east = Math.min(cols - c - 1, radius);
    const north = Math.min(r, radius), south = Math.min(rows - r - 1, radius);
    const cw = Math.min(c, 1), ce = Math.min(cols - c - 1, 1);
    const rn = Math.min(r, 1), rs = Math.min(rows - r - 1, 1);
    const fine = light(scale * (heights[i + ce] - heights[i - cw]) / (cw + ce),
      scale * (heights[i + rs * cols] - heights[i - rn * cols]) / (rn + rs));
    const broad = light(scale * (heights[i + east] - heights[i - west]) / (east + west),
      scale * (heights[i + south * cols] - heights[i - north * cols]) / (north + south));
    // The relief already carries broad lighting. Bring out only the slopes added by this mesh.
    shades[i] = 1 + 0.6 * coverage[i] * (fine - broad);
  }
  return shades;
}

export function buildSurfaceMesh(tiles, fallback, vp, pitch, exaggeration = 1, isWaterAt = () => false,
  landColorAt = () => null, renderHeightAt = null) {
  let step = (tiles.wanted.size && tiles.index?.levels[tiles.level]?.stepKm) || 0.48;
  const pad = 4 * exaggeration * Math.tan(pitch * Math.PI / 180);
  let x0, y0, cols, rows;
  do {
    x0 = Math.floor(vp.x0 / step) * step;
    y0 = Math.floor((vp.y0 - 0.2) / step) * step;
    cols = Math.ceil((vp.x1 - x0) / step) + 1;
    rows = Math.ceil((vp.y1 + pad - y0) / step) + 1;
    if (cols * rows <= MAX_SURFACE_VERTICES) break;
    step *= 2;
  } while (true);
  const n = cols * rows;
  const heights = new Float32Array(n), coverage = new Float32Array(n), spacing = new Uint16Array(n), land = new Uint8Array(n);
  const coarsestSpacing = new Uint16Array(n);
  const geographicHeights = renderHeightAt ? new Float32Array(n) : heights;
  const positions = new Float32Array(n * 3), colors = new Uint8Array(n * 3);
  const indices = new Uint32Array((cols - 1) * (rows - 1) * 6);
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
    const i = r * cols + c;
    const x = x0 + c * step, y = y0 + r * step;
    const { elevationM: h, coverage: weight, elevationResolutionM, elevationCoarsestResolutionM } = tiles.sampleAt(x, y, fallback);
    geographicHeights[i] = h;
    heights[i] = renderHeightAt ? renderHeightAt(x, y, h) : h;
    land[i] = isWaterAt(x, y) ? 0 : 1;
    positions.set([c * step, r * step, heights[i] / 1000], i * 3);
    coverage[i] = weight;
    spacing[i] = elevationResolutionM ?? 0;
    coarsestSpacing[i] = elevationCoarsestResolutionM ?? spacing[i];
    const landColor = landColorAt(x, y);
    colors.set(landColor || [125, 151, 92], i * 3);
    if (c < cols - 1 && r < rows - 1) {
      const at = (r * (cols - 1) + c) * 6;
      indices.set([i, i + cols, i + 1, i + 1, i + cols, i + cols + 1], at);
    }
  }
  const shades = detailLighting(heights, coverage, cols, rows, step, exaggeration);
  return { positions, colors, shades, coverage, spacing, coarsestSpacing, land, indices, heights, geographicHeights, cols, rows, step, x0, y0,
    x1: x0 + (cols - 1) * step, y1: y0 + (rows - 1) * step, vertices: n, triangles: indices.length / 3 };
}
