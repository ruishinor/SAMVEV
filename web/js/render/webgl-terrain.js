// Optional WebGL surface: Existing hex elevations plus bounded Copernicus elevation tiles.
import { ElevationTiles } from "./elevation-tiles.js";
import { LAND_COVER, LAND_COVER_NODATA, SurfaceTiles, atlasValueAt, waterType } from "./surface-tiles.js";
import { COVER_SEASON_TINTS, LAND_COVER_MATERIAL } from "./landcover-material.js";
import { buildSurfaceMesh, sampleMesh, surfaceHeight, surfaceNormal, intersectSurface } from "./terrain-surface.js";
import { canPlaceLegacySettlement, createSurfaceContract, physicalLodForWidth, surfaceSample, SURFACE_KIND } from "./surface-contract.js";
import { reliefDryAt, reliefTerrainMaterial } from "./art/relief.js";
import { illustratedCoverAt, illustrationSeason } from "./art/illustrate.js";
export const TERRAIN_LAYER_TYPES = Object.freeze([
  "elevation", "vegetation", "buildings", "agriculture", "infrastructure",
]);
export const VERTICAL_EXAGGERATION = 1;
export const BASE_SURFACE_OPACITY = 0.30;

const VERTEX_SHADER = `#version 300 es
layout(location = 0) in vec3 a_position;
layout(location = 1) in vec3 a_color;
layout(location = 2) in float a_shade;
uniform vec2 u_origin;
uniform vec4 u_view; // x0, y0, css width, css height
uniform vec3 u_camera; // horizontal scale, vertical scale, vertical exaggeration
uniform vec2 u_pitch; // cosine, sine
out vec3 v_color;
out float v_shade;
out vec2 v_world;
void main() {
  vec2 p = a_position.xy + u_origin;
  float x = (p.x - u_view.x) * u_camera.x;
  float y = (p.y - u_view.y) * u_camera.y - a_position.z * u_camera.x * u_camera.z * u_pitch.y;
  // Camera looks north and down. A higher/southerly surface is nearer, including at 45 degrees.
  float depth = -(p.y - u_view.y) * u_pitch.y - a_position.z * u_camera.z * u_pitch.x;
  float depthRange = u_view.w / u_camera.y + 20.0;
  gl_Position = vec4(2.0 * x / u_view.z - 1.0, 1.0 - 2.0 * y / u_view.w, depth / depthRange, 1.0);
  v_color = a_color;
  v_shade = a_shade;
  v_world = p;
}`;

const FRAGMENT_SHADER = `precision highp float;
precision highp int;
in vec3 v_color;
in float v_shade;
in vec2 v_world;
uniform vec4 u_materialBounds; // world x, y, width, height
uniform sampler2D u_reliefColor;
uniform sampler2D u_dryMask;
uniform sampler2D u_water;
uniform ivec2 u_waterOrigin;
uniform bool u_hasWater;
uniform bool u_worldCoverWater;
#if USE_LAND_COVER
uniform sampler2D u_landCover;
uniform ivec2 u_landCoverOrigin;
uniform float u_coverDetail;
uniform vec3 u_woodTint;
uniform vec3 u_cropTint;
#endif
uniform bool u_hasMaterial;
out vec4 out_color;

int tileCode(sampler2D atlas, ivec2 origin) {
  ivec2 at = ivec2(floor(v_world * 100.0)) - origin;
  if (any(lessThan(at, ivec2(0))) || any(greaterThanEqual(at, textureSize(atlas, 0)))) return 0;
  return int(round(texelFetch(atlas, at, 0).r * 255.0));
}

#if USE_LAND_COVER
${LAND_COVER_MATERIAL}
#endif

void main() {
  if (u_hasMaterial) {
    vec2 uv = (v_world - u_materialBounds.xy) / u_materialBounds.zw;
    int water = u_hasWater ? tileCode(u_water, u_waterOrigin) : 0;
    bool baseWater = texture(u_dryMask, uv).r < 0.5;
    // Keep the base water colour where both maps agree. Painting the whole
    // class-80 tile over open water makes the tile bounds visible at sea.
    if (baseWater && (water == 0 || (u_worldCoverWater && water == 6))) discard;
    if (water >= 2) {
      vec3 sea = vec3(0.14, 0.32, 0.41);
      vec3 fresh = vec3(0.19, 0.42, 0.51);
      out_color = vec4(water == 2 ? sea : fresh, 1.0);
      return;
    }
    vec4 relief = texture(u_reliefColor, uv);
    vec3 ground = mix(v_color, relief.rgb, relief.a);
    float shade = v_shade;
#if USE_LAND_COVER
    int cover = tileCode(u_landCover, u_landCoverOrigin);
    ground = coverMaterial(cover, ground, u_coverDetail);
    // Subdue height variation in built-up areas so building outlines stand out.
    if (cover == 50) shade = mix(1.0, v_shade, 0.55);
#endif
    out_color = vec4(ground * shade, 1.0);
  } else {
    out_color = vec4(v_color * v_shade, ${BASE_SURFACE_OPACITY.toFixed(2)});
  }
}`;

function compileShader(gl, type, source) {
  const shader = gl.createShader(type);
  if (!shader) throw new Error("could not create a WebGL shader");
  gl.shaderSource(shader, source);
  gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) {
    const message = gl.getShaderInfoLog(shader) || "unknown shader error";
    gl.deleteShader(shader);
    throw new Error(`could not compile WebGL terrain shader: ${message}`);
  }
  return shader;
}

function createProgram(gl, useLandCover = false) {
  const source = `#version 300 es\n#define USE_LAND_COVER ${useLandCover ? 1 : 0}\n${FRAGMENT_SHADER}`;
  const vertex = compileShader(gl, gl.VERTEX_SHADER, VERTEX_SHADER);
  let fragment;
  let program;
  try {
    fragment = compileShader(gl, gl.FRAGMENT_SHADER, source);
    program = gl.createProgram();
    if (!program) throw new Error("could not create a WebGL terrain program");
    gl.attachShader(program, vertex);
    gl.attachShader(program, fragment);
    gl.linkProgram(program);
  } finally {
    gl.deleteShader(vertex);
    if (fragment) gl.deleteShader(fragment);
  }
  if (!gl.getProgramParameter(program, gl.LINK_STATUS)) {
    const message = gl.getProgramInfoLog(program) || "unknown program error";
    gl.deleteProgram(program);
    throw new Error(`could not link WebGL terrain program: ${message}`);
  }
  const locations = {
    position: gl.getAttribLocation(program, "a_position"),
    color: gl.getAttribLocation(program, "a_color"),
    shade: gl.getAttribLocation(program, "a_shade"),
    view: gl.getUniformLocation(program, "u_view"),
    camera: gl.getUniformLocation(program, "u_camera"),
    pitch: gl.getUniformLocation(program, "u_pitch"),
    origin: gl.getUniformLocation(program, "u_origin"),
    hasMaterial: gl.getUniformLocation(program, "u_hasMaterial"),
    materialBounds: gl.getUniformLocation(program, "u_materialBounds"),
    reliefColor: gl.getUniformLocation(program, "u_reliefColor"),
    dryMask: gl.getUniformLocation(program, "u_dryMask"),
    water: gl.getUniformLocation(program, "u_water"),
    waterOrigin: gl.getUniformLocation(program, "u_waterOrigin"),
    hasWater: gl.getUniformLocation(program, "u_hasWater"),
    worldCoverWater: gl.getUniformLocation(program, "u_worldCoverWater"),
    landCover: gl.getUniformLocation(program, "u_landCover"),
    landCoverOrigin: gl.getUniformLocation(program, "u_landCoverOrigin"),
    coverDetail: gl.getUniformLocation(program, "u_coverDetail"),
    woodTint: gl.getUniformLocation(program, "u_woodTint"),
    cropTint: gl.getUniformLocation(program, "u_cropTint"),
  };
  return { program, locations };
}

function landHeight(world, cell) {
  if (world.water[cell]) return 0;
  const elevation = world.raw.elev[cell];
  if (!Number.isFinite(elevation)) throw new TypeError(`terrain elevation ${cell} is not finite`);
  return elevation / 1000;
}

function cornerHeight(world, cell, direction) {
  const adjacent = world.grid.neighbour(cell, direction);
  const previous = world.grid.neighbour(cell, (direction + 5) % 6);
  return (landHeight(world, cell) + (adjacent < 0 ? landHeight(world, cell) : landHeight(world, adjacent)) +
    (previous < 0 ? landHeight(world, cell) : landHeight(world, previous))) / 3;
}

function coarseSurfaceAt(world, x, y, withNormal = false) {
  const cell = world.grid.cellAt(x, y);
  if (cell < 0 || world.water[cell]) return 0;
  const cx = world.grid.cx(cell), cy = world.grid.cy(cell);
  const centerHeight = landHeight(world, cell) * 1000;
  for (let d = 0; d < 6; d++) {
    const [ax, ay] = world.grid.corners[d];
    const [bx, by] = world.grid.corners[(d + 1) % 6];
    const det = ax * by - ay * bx;
    const u = ((x - cx) * by - (y - cy) * bx) / det;
    const v = (ax * (y - cy) - ay * (x - cx)) / det;
    if (u >= -1e-8 && v >= -1e-8 && u + v <= 1 + 1e-8) {
      const hA = cornerHeight(world, cell, d) * 1000;
      const hB = cornerHeight(world, cell, (d + 1) % 6) * 1000;
      const height = centerHeight * (1 - u - v) + hA * u + hB * v;
      if (!withNormal) return height;
      const gx = ((hA - centerHeight) * by - (hB - centerHeight) * ay) / det;
      const gy = (ax * (hB - centerHeight) - bx * (hA - centerHeight)) / det;
      return { elevationM: height, normal: surfaceNormal(gx, gy, 1) };
    }
  }
  return centerHeight;
}

export function terrainElevationAt(world, x, y) {
  return coarseSurfaceAt(world, x, y);
}

function intersectCoarseSurface(world, x, groundY, heightScale) {
  const { grid } = world;
  const lo = groundY - 200 * heightScale, hi = groundY + 4000 * heightScale;
  const { r0, r1, c0, c1 } = grid.range(x, lo, x, hi);
  let hit = null;
  for (let r = r1; r >= r0; r--) for (let c = c0; c <= c1; c++) {
    const cell = r * grid.cols + c;
    const dx = x - grid.cx(cell), cy = grid.cy(cell);
    if (world.water[cell] !== 0 || Math.abs(dx) > grid.W / 2 || cy + grid.R < lo || cy - grid.R > hi) continue;
    const center = landHeight(world, cell) * 1000;
    for (let d = 0; d < 6; d++) {
      const [ax, ay] = grid.corners[d], [bx, by] = grid.corners[(d + 1) % 6];
      const det = ax * by - ay * bx;
      const a = cornerHeight(world, cell, d) * 1000 - center;
      const b = cornerHeight(world, cell, (d + 1) % 6) * 1000 - center;
      const gx = (a * by - b * ay) / det, gy = (ax * b - bx * a) / det;
      const dy = (groundY - cy + (center + gx * dx) * heightScale) / (1 - gy * heightScale);
      const u = (dx * by - dy * bx) / det, v = (ax * dy - ay * dx) / det;
      if (u >= -1e-8 && v >= -1e-8 && u + v <= 1 + 1e-8 && (hit === null || cy + dy > hit)) hit = cy + dy;
    }
  }
  return hit;
}

function terrainShade(world, cell, verticalExaggeration) {
  const { grid } = world;
  const x = grid.cx(cell), y = grid.cy(cell), z = landHeight(world, cell);
  let xx = 0, xy = 0, yy = 0, xz = 0, yz = 0;
  for (let d = 0; d < 6; d++) {
    const neighbour = grid.neighbour(cell, d);
    if (neighbour < 0 || world.water[neighbour]) continue;
    const dx = grid.cx(neighbour) - x, dy = grid.cy(neighbour) - y;
    const dz = (landHeight(world, neighbour) - z) * verticalExaggeration;
    xx += dx * dx;
    xy += dx * dy;
    yy += dy * dy;
    xz += dx * dz;
    yz += dy * dz;
  }
  const det = xx * yy - xy * xy;
  const gx = det ? (xz * yy - yz * xy) / det : 0;
  const gy = det ? (yz * xx - xz * xy) / det : 0;
  const inv = 1 / Math.hypot(gx, gy, 1);
  const facing = Math.max(0, (-gx * -0.45 - gy * -0.55 + inv * 0.72) * inv);
  return 0.75 + 0.45 * facing;
}

export function projectTerrainPoint(view, x, y, elevationM = 0, pitch = 0, verticalExaggeration = VERTICAL_EXAGGERATION) {
  const radians = (pitch * Math.PI) / 180;
  const px = (x - view.x0) * view.s;
  const py = (y - view.y0) * (view.yScale ?? view.s) -
    (elevationM / 1000) * verticalExaggeration * view.s * Math.sin(radians);
  return [2 * px / view.cssW - 1, 1 - 2 * py / view.cssH];
}

/** Build a triangle fan for each land hex, with corner heights shared across the three touching samples. */
export function buildTerrainMesh(world) {
  const { grid, raw } = world || {};
  if (!grid || !raw || !Array.isArray(raw.elev) || raw.elev.length !== grid.size ||
      !world.water || world.water.length !== grid.size) {
    throw new TypeError("terrain mesh requires a prepared world with one elevation and water value per hex");
  }
  const cells = [];
  for (let i = 0; i < grid.size; i++) if (world.water[i] === 0) cells.push(i);
  const positions = new Float32Array(cells.length * 7 * 3);
  const colors = new Uint8Array(cells.length * 7 * 3);
  const shades = new Float32Array(cells.length * 7);
  const indices = new Uint32Array(cells.length * 18);
  let vertex = 0, index = 0;
  for (const cell of cells) {
    const x = grid.cx(cell), y = grid.cy(cell);
    const color = world.terrainColors?.[cell] || [125, 151, 92];
    const shade = terrainShade(world, cell, VERTICAL_EXAGGERATION);
    const put = (px, py, z) => {
      positions[vertex * 3] = px;
      positions[vertex * 3 + 1] = py;
      positions[vertex * 3 + 2] = z;
      colors[vertex * 3] = color[0];
      colors[vertex * 3 + 1] = color[1];
      colors[vertex * 3 + 2] = color[2];
      shades[vertex] = shade;
      return vertex++;
    };
    const center = put(x, y, landHeight(world, cell));
    const corners = [];
    for (let d = 0; d < 6; d++) {
      const a = grid.neighbour(cell, d), b = grid.neighbour(cell, (d + 5) % 6);
      const z = cornerHeight(world, cell, d);
      const [cx, cy] = grid.corners[d];
      corners.push(put(x + cx, y + cy, z));
    }
    for (let d = 0; d < 6; d++) {
      indices[index++] = center;
      indices[index++] = corners[d];
      indices[index++] = corners[(d + 1) % 6];
    }
  }
  return {
    positions, colors, shades, indices, cells: cells.length,
    vertices: vertex, triangles: index / 3, hexRadiusKm: grid.R,
  };
}

export class WebGLTerrainRenderer {
  constructor(world, { onUnavailable = null, onChange = null } = {}) {
    this.world = world;
    this.canvas = document.createElement("canvas");
    this.available = false;
    this.error = null;
    this.onUnavailable = onUnavailable;
    this.layers = new Map();
    this.uploadMs = 0;
    this.submissionMs = [];
    this.compositionMs = [];
    this.gpuMs = [];
    this.pendingGpuQuery = null;
    let gl = null;
    try {
      gl = this.canvas.getContext("webgl2", {
        alpha: true, antialias: false, depth: true, stencil: false, premultipliedAlpha: false,
      });
    } catch (error) {
      this.error = error;
    }
    if (!gl) {
      this.error ||= new Error("WebGL 2 is not available");
      return;
    }
    this.gl = gl;
    const info = gl.getExtension("WEBGL_debug_renderer_info");
    this.device = info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
    try {
      this.timerQueryExtension = gl.getExtension("EXT_disjoint_timer_query_webgl2");
      this.mesh = buildTerrainMesh(world);
      this.baseProgram = createProgram(gl);
      this.positionBuffer = gl.createBuffer();
      this.colorBuffer = gl.createBuffer();
      this.shadeBuffer = gl.createBuffer();
      this.indexBuffer = gl.createBuffer();
      if (!this.positionBuffer || !this.colorBuffer || !this.shadeBuffer || !this.indexBuffer) throw new Error("could not create WebGL terrain buffers");
      const t0 = performance.now();
      gl.bindBuffer(gl.ARRAY_BUFFER, this.positionBuffer);
      gl.bufferData(gl.ARRAY_BUFFER, this.mesh.positions, gl.STATIC_DRAW);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.colorBuffer);
      gl.bufferData(gl.ARRAY_BUFFER, this.mesh.colors, gl.STATIC_DRAW);
      gl.bindBuffer(gl.ARRAY_BUFFER, this.shadeBuffer);
      gl.bufferData(gl.ARRAY_BUFFER, this.mesh.shades, gl.STATIC_DRAW);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.indexBuffer);
      gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, this.mesh.indices, gl.STATIC_DRAW);
      this.uploadMs = performance.now() - t0;
      this.detailBuffers = Object.fromEntries(["position", "color", "shade", "index"].map(k => [k, gl.createBuffer()]));
      if (Object.values(this.detailBuffers).some(b => !b)) throw new Error("Could not create terrain detail buffers");
      this.textures = [gl.createTexture(), gl.createTexture()];
      this.surfaceTextures = [{ name: "water", unit: 2 }, { name: "landCover", unit: 3 }]
        .map(entry => ({ ...entry, texture: gl.createTexture(), uploaded: null }));
      if (this.textures.some(texture => !texture)) throw new Error("Could not create terrain material textures");
      if (this.surfaceTextures.some(entry => !entry.texture)) throw new Error("Could not create surface textures");
      this.available = true;
      this.tiles = new ElevationTiles(world.raw.projection, onChange);
      this.waterTiles = new SurfaceTiles(world.raw.projection, onChange);
      this.landCoverTiles = new SurfaceTiles(world.raw.projection, onChange, LAND_COVER);
      void this.tiles.init();
      void this.waterTiles.init();
      void this.landCoverTiles.init();
      this.canvas.addEventListener("webglcontextlost", (event) => {
        event.preventDefault();
        this.disable(new Error("WebGL context was lost"));
      });
    } catch (error) {
      this.disable(error);
    }
  }

  disable(error) {
    this.available = false;
    this.error = error;
    this.tiles?.dispose();
    this.waterTiles?.dispose();
    this.landCoverTiles?.dispose();
    if (this.gl) {
      for (const buffer of [this.positionBuffer, this.colorBuffer, this.shadeBuffer, this.indexBuffer, ...Object.values(this.detailBuffers || {})]) {
        if (buffer) this.gl.deleteBuffer(buffer);
      }
      if (this.baseProgram) this.gl.deleteProgram(this.baseProgram.program);
      if (this.coverProgram) this.gl.deleteProgram(this.coverProgram.program);
      for (const texture of this.textures || []) if (texture) this.gl.deleteTexture(texture);
      for (const entry of this.surfaceTextures || []) if (entry.texture) this.gl.deleteTexture(entry.texture);
      if (this.pendingGpuQuery) this.gl.deleteQuery(this.pendingGpuQuery);
    }
    this.detailMesh = null;
    this.material = null;
    this.uploadedMaterial = null;
    this.surfaceTextures = null;
    this.waterAtlas = this.landCoverAtlas = null;
    this.worldCoverWater = false;
    this.onUnavailable?.(error);
  }

  elevationAt(x, y) {
    return this.waterCodeAt(x, y) || this.classifyAt(x, y) === SURFACE_KIND.LAND ?
      (surfaceHeight(this.detailMesh, x, y) ?? terrainElevationAt(this.world, x, y)) : 0;
  }

  waterCodeAt(x, y) {
    return this.materialAt(x, y) ? atlasValueAt(this.waterAtlas, x, y) : 0;
  }

  coverAt(x, y) {
    if (!this.materialAt(x, y)) return null;
    const code = atlasValueAt(this.landCoverAtlas, x, y);
    if (!code || code === LAND_COVER_NODATA) return null;
    const { classes, year } = this.landCoverTiles.index;
    return { classification: classes[code], code, source: "esa-worldcover", year, resolutionM: 10 };
  }

  classifyAt(x, y) {
    if (!Number.isFinite(x) || !Number.isFinite(y)) return SURFACE_KIND.UNKNOWN;
    const cell = this.world.grid.cellAt(x, y);
    if (cell < 0 || x < 0 || y < 0 || x >= this.world.raw.width || y >= this.world.raw.height) return SURFACE_KIND.OUTSIDE;
    const type = this.world.water[cell];
    const detailed = this.waterCodeAt(x, y);
    if (detailed) return detailed === 1 ? SURFACE_KIND.LAND : SURFACE_KIND.WATER;
    const material = this.materialAt(x, y);
    if (material && (type >= 0 || material.rasterAt(cell, x, y))) {
      return reliefDryAt(material, x, y) ? SURFACE_KIND.LAND : SURFACE_KIND.WATER;
    }
    return canPlaceLegacySettlement(cell, this.world.water) ? SURFACE_KIND.LAND :
      type > 0 ? SURFACE_KIND.WATER : SURFACE_KIND.UNKNOWN;
  }

  materialAt(x, y) {
    const material = this.material;
    return material && x >= material.x0 && x <= material.x1 && y >= material.y0 && y <= material.y1 ? material : null;
  }

  querySurface(x, y) {
    const kind = this.classifyAt(x, y);
    if (kind === SURFACE_KIND.OUTSIDE || kind === SURFACE_KIND.UNKNOWN) return { kind };
    const cell = this.world.grid.cellAt(x, y);
    const material = this.materialAt(x, y);
    const raster = material?.rasterAt(cell, x, y);
    const code = this.waterCodeAt(x, y);
    const waterSource = this.worldCoverWater ? "esa-worldcover" : "kartverket-n50";
    const classificationSource = code ? waterSource : raster ? "relief-mask" : "world-hex";
    const classificationResolutionM = code ? 10 : raster ? 1000 : null;
    const coverObservation = this.coverAt(x, y);
    if (kind === SURFACE_KIND.WATER && !code) {
      return { kind, classificationSource, classificationResolutionM, coverObservation, elevationM: null,
        renderElevationM: 0, normal: [0, 0, 1], geometry: "water-plane", material: "legacy-water" };
    }
    const detailed = sampleMesh(this.detailMesh, x, y);
    const coarse = detailed ? null : coarseSurfaceAt(this.world, x, y, true);
    const geometry = detailed ?? (typeof coarse === "number" ? { elevationM: coarse } : coarse);
    const elevationM = code ? surfaceHeight(this.detailMesh, x, y, this.detailMesh?.geographicHeights) : geometry.elevationM;
    const table = this.world.tables?.cover;
    const id = this.world.cover?.[cell];
    const coarseCover = id > 0 && this.world.water[cell] === 0 && table?.find(t => t.id === id)?.key;
    const fallbackCover = (raster ? illustratedCoverAt(x, y) : null) ??
      (coarseCover ? { classification: coarseCover, source: "world-hex", resolutionM: null } : null);
    // WorldCover class 80 leaves the prior ground colour unchanged in the shader.
    // The illustration is clipped out wherever a valid WorldCover pixel exists, including 80.
    const usesWorldCover = kind === SURFACE_KIND.LAND && coverObservation && coverObservation.code !== 80;
    const landCover = usesWorldCover ? coverObservation : coverObservation?.code === 80 ?
      (raster ? null : (coarseCover ? { classification: coarseCover, source: "world-hex", resolutionM: null } : null)) : fallbackCover;
    const elevationCoverage = detailed?.coverage ?? 0;
    const elevationSource = !Number.isFinite(elevationM) ? null :
      elevationCoverage >= 1 - 1e-7 ? "copernicus-glo-30" :
      elevationCoverage > 0 ? "copernicus-glo-30+world-hex" : "world-hex";
    return {
      ...geometry, kind, classificationSource, classificationResolutionM, classificationCoverage: code ? 1 : 0,
      elevationM, renderElevationM: geometry.elevationM, waterType: waterType(code),
      landCover: kind === SURFACE_KIND.LAND ? landCover : null, coverObservation,
      elevationSource,
      geometry: detailed ? "terrain-grid" : "hex-mesh",
      meshResolutionM: detailed ? detailed.meshResolutionM : this.world.grid.R * 1000,
      material: code >= 2 ? (this.worldCoverWater ? "worldcover-water" : "n50-water") : usesWorldCover ? "worldcover" :
        raster ? "shaded-relief" : "hex-color",
      reliefResolutionM: raster ? material.resolutionAt(x, y) : null,
    };
  }

  surfaceAt(x, y) {
    return surfaceSample(x, y, this.querySurface(x, y));
  }

  raycast(x, groundY, heightScale) {
    if (!this.available) return null;
    const mesh = this.detailMesh;
    if (!mesh || x < mesh.x0 || x > mesh.x1 || groundY + 4000 * heightScale < mesh.y0 || groundY - 200 * heightScale > mesh.y1) {
      return intersectCoarseSurface(this.world, x, groundY, heightScale) ?? groundY;
    }
    return intersectSurface(mesh, x, groundY, heightScale,
      (px, py) => this.waterCodeAt(px, py) !== 0 || this.classifyAt(px, py) === SURFACE_KIND.LAND) ?? groundY;
  }

  uploadMaterial(material) {
    const gl = this.gl;
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    try {
      for (const [i, texture] of this.textures.entries()) {
        gl.activeTexture(gl.TEXTURE0 + i);
        gl.bindTexture(gl.TEXTURE_2D, texture);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
        if (i === 0) gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, material.color);
        else gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, material.cols, material.rows, 0, gl.RED, gl.UNSIGNED_BYTE, material.mask);
      }
    } finally {
      gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4);
      gl.activeTexture(gl.TEXTURE0);
    }
  }

  bindSurfaceTextures(detail, locations) {
    const gl = this.gl;
    for (const entry of this.surfaceTextures) {
      const { name, unit, texture } = entry;
      const atlas = detail ? this[`${name}Atlas`] : null;
      gl.uniform1i(locations[name], unit);
      if (!atlas && !entry.uploaded) continue;
      gl.activeTexture(gl.TEXTURE0 + unit);
      gl.bindTexture(gl.TEXTURE_2D, texture);
      if (entry.uploaded !== atlas) {
        gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
        gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
        gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, atlas?.cols ?? 1, atlas?.rows ?? 1, 0, gl.RED, gl.UNSIGNED_BYTE, atlas?.values ?? null);
        gl.pixelStorei(gl.UNPACK_ALIGNMENT, 4);
        entry.uploaded = atlas;
      }
      if (atlas) gl.uniform2i(locations[`${name}Origin`], atlas.col0, atlas.row0);
    }
    gl.activeTexture(gl.TEXTURE0);
  }

  prepareDetail(vp, pitch, useRelief = true) {
    this.tiles.update(vp, pitch);
    this.waterTiles.update(vp, pitch);
    this.landCoverTiles.update(vp, pitch);
    const widthKm = vp.widthKm ?? (vp.cssW / vp.s);
    this.waterAtlas = useRelief ? this.waterTiles.atlas() : null;
    this.landCoverAtlas = useRelief ? this.landCoverTiles.atlas() : null;
    this.worldCoverWater = false;
    // These WorldCover pilots are away from the national water tiles. When national
    // hydrography is present, it supplies the water classification for the viewport.
    if (useRelief && !this.waterAtlas) {
      this.waterAtlas = this.landCoverTiles.permanentWaterAtlas();
      this.worldCoverWater = Boolean(this.waterAtlas);
    }
    const material = useRelief ? reliefTerrainMaterial(this.world, vp, pitch, widthKm, this.waterAtlas, this.landCoverAtlas) : null;
    this.material = material;
    const signature = material ? `${vp.x0},${vp.y0},${vp.x1},${vp.y1},${vp.s},${widthKm},${pitch},${this.tiles.revision},${material.key}` : null;
    if (signature === this.detailSignature) return;
    this.detailSignature = signature;
    this.surfaceRevision = (this.surfaceRevision || 0) + 1;
    const start = performance.now();
    const fallbackColor = [125, 151, 92];
    this.detailMesh = material ? buildSurfaceMesh(this.tiles, (x, y) => terrainElevationAt(this.world, x, y), vp, pitch,
      VERTICAL_EXAGGERATION, (x, y) => this.classifyAt(x, y) === SURFACE_KIND.WATER, (x, y) => {
        const cell = this.world.grid.cellAt(x, y);
        return (cell >= 0 && this.world.water[cell] === 0 && this.world.terrainColors?.[cell]) || fallbackColor;
      }, this.waterAtlas ? (x, y, height) => this.waterCodeAt(x, y) === 2 ? 0 : height : null) : null;
    this.meshBuildMs = performance.now() - start;
    if (!this.detailMesh) return;
    const gl = this.gl;
    for (const [name, array] of [["position", this.detailMesh.positions], ["color", this.detailMesh.colors],
      ["shade", this.detailMesh.shades], ["index", this.detailMesh.indices]]) {
      const target = name === "index" ? gl.ELEMENT_ARRAY_BUFFER : gl.ARRAY_BUFFER;
      gl.bindBuffer(target, this.detailBuffers[name]); gl.bufferData(target, array, gl.DYNAMIC_DRAW);
    }
  }

  collectGpuTiming() {
    const gl = this.gl;
    const extension = this.timerQueryExtension;
    const query = this.pendingGpuQuery;
    if (!gl || !extension || !query || !gl.getQueryParameter(query, gl.QUERY_RESULT_AVAILABLE)) return;
    if (!gl.getParameter(extension.GPU_DISJOINT_EXT)) {
      this.gpuMs.push(gl.getQueryParameter(query, gl.QUERY_RESULT) / 1e6);
      if (this.gpuMs.length > 60) this.gpuMs.shift();
    }
    gl.deleteQuery(query);
    this.pendingGpuQuery = null;
  }

  registerLayer(layer) {
    if (!this.available) throw new Error("WebGL terrain layers need an active WebGL 2 renderer");
    if (!layer || typeof layer.id !== "string" || !layer.id || !TERRAIN_LAYER_TYPES.includes(layer.type) ||
        typeof layer.draw !== "function") {
      throw new TypeError(`terrain layer must provide an id, a supported type (${TERRAIN_LAYER_TYPES.join(", ")}), and draw(gl, frame)`);
    }
    this.layers.set(layer.id, layer);
    return () => this.layers.delete(layer.id);
  }

  draw(ctx, vp, world, pitch = 0, { useRelief, drawFallback } = {}) {
    const gl = this.gl;
    if (!this.available || gl.isContextLost()) {
      if (this.available) this.disable(new Error("WebGL context was lost"));
      return false;
    }
    const width = Math.max(1, Math.ceil(vp.cssW * vp.dpr));
    const height = Math.max(1, Math.ceil(vp.cssH * vp.dpr));
    if (this.canvas.width !== width || this.canvas.height !== height) {
      this.canvas.width = width;
      this.canvas.height = height;
    }
    try {
      this.prepareDetail(vp, pitch, useRelief);
      if (this.material && this.material !== this.uploadedMaterial) {
        this.uploadMaterial(this.material);
        this.uploadedMaterial = this.material;
      }
      const detail = this.detailMesh;
      const useLandCover = Boolean(detail && this.landCoverAtlas);
      // Keep the land-cover material work out of the shader used beyond the cover tiles.
      const { program, locations } = useLandCover
        ? (this.coverProgram ??= createProgram(gl, true))
        : this.baseProgram;
      this.collectGpuTiming();
      const gpuQuery = this.timerQueryExtension && !this.pendingGpuQuery ? gl.createQuery() : null;
      const t0 = performance.now();
      gl.viewport(0, 0, width, height);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.useProgram(program);
      gl.bindBuffer(gl.ARRAY_BUFFER, detail ? this.detailBuffers.position : this.positionBuffer);
      gl.enableVertexAttribArray(locations.position);
      gl.vertexAttribPointer(locations.position, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, detail ? this.detailBuffers.color : this.colorBuffer);
      gl.enableVertexAttribArray(locations.color);
      gl.vertexAttribPointer(locations.color, 3, gl.UNSIGNED_BYTE, true, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, detail ? this.detailBuffers.shade : this.shadeBuffer);
      gl.enableVertexAttribArray(locations.shade);
      gl.vertexAttribPointer(locations.shade, 1, gl.FLOAT, false, 0, 0);
      if (detail) {
        const { x0, y0, width, height } = this.material;
        gl.uniform4f(locations.materialBounds, x0, y0, width, height);
        for (const [i, texture] of this.textures.entries()) {
          gl.activeTexture(gl.TEXTURE0 + i);
          gl.bindTexture(gl.TEXTURE_2D, texture);
        }
        gl.activeTexture(gl.TEXTURE0);
        gl.uniform1i(locations.reliefColor, 0);
        gl.uniform1i(locations.dryMask, 1);
      }
      this.bindSurfaceTextures(detail, locations);
      gl.uniform1i(locations.hasWater, detail && this.waterAtlas ? 1 : 0);
      gl.uniform1i(locations.worldCoverWater, this.worldCoverWater ? 1 : 0);
      if (useLandCover) {
        gl.uniform1f(locations.coverDetail, Math.max(0, Math.min(1, (8 - (vp.widthKm ?? vp.cssW / vp.s)) / 6)));
        const { wood, crop } = COVER_SEASON_TINTS[illustrationSeason()];
        gl.uniform3fv(locations.woodTint, wood);
        gl.uniform3fv(locations.cropTint, crop);
      }
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, detail ? this.detailBuffers.index : this.indexBuffer);
      gl.uniform2f(locations.origin, detail?.x0 ?? 0, detail?.y0 ?? 0);
      gl.uniform1i(locations.hasMaterial, detail ? 1 : 0);
      const radians = (pitch * Math.PI) / 180;
      gl.uniform4f(locations.view, vp.x0, vp.y0, vp.cssW, vp.cssH);
      gl.uniform3f(locations.camera, vp.s, vp.yScale ?? vp.s, VERTICAL_EXAGGERATION);
      gl.uniform2f(locations.pitch, Math.cos(radians), Math.sin(radians));
      gl.enable(gl.DEPTH_TEST);
      gl.depthFunc(gl.LEQUAL);
      if (gpuQuery) gl.beginQuery(this.timerQueryExtension.TIME_ELAPSED_EXT, gpuQuery);
      try {
        gl.drawElements(gl.TRIANGLES, (detail ?? this.mesh).indices.length, gl.UNSIGNED_INT, 0);
        const viewWidthKm = vp.widthKm ?? (vp.cssW / vp.s);
        const surface = createSurfaceContract({
          projection: world.raw.projection,
          widthKm: viewWidthKm,
          sample: (x, y) => this.querySurface(x, y),
          project: (x, y, elevationM) => projectTerrainPoint(vp, x, y, elevationM, pitch),
        });
        const frame = { world, view: vp, pitch, scale: vp.s, verticalExaggeration: VERTICAL_EXAGGERATION,
          surface, physicalLod: physicalLodForWidth(viewWidthKm),
          project: (x, y, elevationM = 0) => projectTerrainPoint(vp, x, y, elevationM, pitch) };
        for (const [id, layer] of this.layers) {
          try {
            layer.draw(gl, frame);
          } catch (error) {
            this.layers.delete(id);
            console.error(`terrain layer "${id}" failed and was removed`, error);
          }
        }
      } finally {
        if (gpuQuery) {
          gl.endQuery(this.timerQueryExtension.TIME_ELAPSED_EXT);
          this.pendingGpuQuery = gpuQuery;
        }
      }
      this.submissionMs.push(performance.now() - t0);
      if (this.submissionMs.length > 60) this.submissionMs.shift();
      if (detail) {
        const { lakes, x0, y0, width, height } = this.material;
        ctx.drawImage(lakes, x0, y0, width, height);
      } else drawFallback?.();
      const compositionStart = performance.now();
      ctx.save();
      try {
        ctx.setTransform(1, 0, 0, 1, 0, 0);
        ctx.drawImage(this.canvas, 0, 0);
      } finally {
        ctx.restore();
      }
      this.compositionMs.push(performance.now() - compositionStart);
      if (this.compositionMs.length > 60) this.compositionMs.shift();
      return true;
    } catch (error) {
      this.disable(error);
      return false;
    }
  }

  stats() {
    if (this.available) this.collectGpuTiming();
    const median = (samples) => {
      const sorted = [...samples].sort((a, b) => a - b);
      return sorted.length ? +sorted[sorted.length >> 1].toFixed(2) : null;
    };
    return {
      available: this.available, error: this.error?.message || null,
      waterTiles: this.waterTiles?.stats() ?? null,
      landCoverTiles: this.landCoverTiles?.stats() ?? null,
      worldCoverWaterBytes: this.worldCoverWater ? this.waterAtlas.values.byteLength : 0,
      device: this.device ?? null,
      hexRadiusKm: this.mesh?.hexRadiusKm ?? null, verticalExaggeration: VERTICAL_EXAGGERATION, cells: this.mesh?.cells ?? 0,
      triangles: this.mesh?.triangles ?? 0, uploadMs: +this.uploadMs.toFixed(2),
      cpuSubmissionMedianMs: median(this.submissionMs),
      submissionSamples: this.submissionMs.length,
      canvasCompositionMedianMs: median(this.compositionMs),
      compositionSamples: this.compositionMs.length,
      gpuTimingSupported: !!this.timerQueryExtension,
      gpuMedianMs: median(this.gpuMs),
      gpuSamples: this.gpuMs.length,
      tiles: this.tiles?.stats() ?? null,
      detailVertices: this.detailMesh?.vertices ?? 0,
      detailTriangles: this.detailMesh?.triangles ?? 0,
      detailSpacingM: this.detailMesh ? this.detailMesh.step * 1000 : null,
      meshBuildMs: this.meshBuildMs ?? null,
      detailBytes: this.detailMesh ? [...new Set(["positions", "colors", "shades", "coverage", "spacing", "land", "indices",
        "heights", "geographicHeights"].map(k => this.detailMesh[k]))].reduce((n, data) => n + data.byteLength, 0) : 0,
      surfaceOpacity: this.material ? 1 : BASE_SURFACE_OPACITY,
      materialBytes: this.material ? this.material.color.width * this.material.color.height * 4 + this.material.mask.byteLength : 0,
      landVertices: this.detailMesh ? this.detailMesh.land.reduce((n, v) => n + (v > 0.5), 0) : 0,
    };
  }
}
