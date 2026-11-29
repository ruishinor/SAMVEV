// Mapped N50 building areas and points, and separately licensed building outlines.
import { TerrainTiles } from "./elevation-tiles.js";
import {
  DETAIL_SPAN_KM as SPAN, detailPaths, readDetailTile,
  validateLillestromIndex, viewIntersectsLillestrom,
} from "./detail-tiles.js";
export { boundedGunzip } from "./detail-tiles.js";

const MAX_RAW = 8 * 1024 * 1024;
const LIMITS = Object.freeze({ entries: 16, bytes: 32 * 1024 * 1024, requests: 2 });
const KINDS = new Map([["building-area","Polygon"],["building-point","Point"],["roof-edge","LineString"]]);
export function validateBuildingIndex(doc, projection) {
  if (doc?.version !== 1 || doc.source !== "Kartverket N50 Kartdata" ||
      doc.licence !== "CC BY 4.0" || doc.tileSpanKm !== SPAN ||
      JSON.stringify(doc.projection) !== JSON.stringify(projection) ||
      !Array.isArray(doc.tiles) || doc.tiles.length > 48) throw Error("Invalid N50 building index");
  const keys = new Set();
  for (const t of doc.tiles) {
    if (!Number.isInteger(t.x) || !Number.isInteger(t.y) || t.x < 154 || t.x > 161 ||
        t.y < 370 || t.y > 375 || t.level !== 0 || t.key !== `0-${t.x}-${t.y}` ||
        keys.has(t.key) || !Number.isInteger(t.features) || t.features < 0 || t.features > 12000 ||
        !Number.isInteger(t.bytes) || t.bytes < 20 || t.bytes > 512 * 1024 ||
        !/^[a-f0-9]{64}$/.test(t.sha256) || t.path !== `tiles/${t.key}-${t.sha256.slice(0,12)}.bin`)
      throw Error("Invalid building tile descriptor");
    keys.add(t.key);
  }
  return doc;
}

export async function decodeBuildingTile(buffer, t, index) {
  const osm = index.source === "OpenStreetMap contributors";
  const overture = index.source === "Overture Maps Foundation buildings";
  const provider = overture ? "overture" : osm ? "osm" : "n50";
  const started = performance.now();
  const source = await readDetailTile(buffer, t, provider === "n50" ? MAX_RAW : 16 * 1024 * 1024);
  const features = [];
  let vertices = 0;
  for (const f of source.features) {
    if (provider === "n50" ? !KINDS.has(f.kind) : f.kind !== "building-area") continue;
    const g = f.geometry;
    if (typeof f.id !== "string" || !f.id) throw Error("Invalid building identity");
    const validSource = overture ? f.id.startsWith("overture:building-area:") && f.attrs?.kind === "building-area" :
      osm ? f.id.startsWith("osm:") && f.attrs?.kind === "building-area" && typeof f.attrs?.building === "string" :
        f.sourceClass === (f.kind === "roof-edge" ? "Takkant" : "Bygning");
    if (g?.type !== KINDS.get(f.kind) ||
        !Number.isInteger(f.part) || f.part < 0 || !validSource)
      throw Error("Invalid building feature");
    const path = detailPaths(g, t, index.projection);
    if (overture) path.directions = path.rings.map((ring, i) => (signedArea(ring) > 0) === (i === 0) ? 1 : -1);
    vertices += path.vertices;
    features.push({id:f.id, part:f.part, kind:f.kind, provider, ...path,
      representation: provider === "n50" ? f.kind : "mapped-outline",
      sourceClass: overture ? f.attrs.class : osm ? f.attrs.building : f.sourceClass,
      attrs: overture ? undefined : f.attrs});
  }
  // Retained typed-array bytes + conservative allowance for parsed attributes and objects.
  // This is a cache accounting estimate, not a browser heap measurement.
  return {features, vertices, decodeMs: performance.now() - started,
    byteLength: source.rawBytes + vertices * 16 + features.length * 256};
}

const FORMAT = {
  root:"terrain/buildings/n50/", validate:validateBuildingIndex, decode:decodeBuildingTile,
  levelForWidth:width=>width<=10 ? 0 : -1, spacingM:[null],
  fallbackMessage:"Building detail could not load. Showing the existing settlements."
};

function inRing(r,x,y) {
  let inside=false;
  for(let i=0,j=r.length-2;i<r.length;j=i,i+=2) {
    if ((r[i+1]>y)!==(r[j+1]>y) && x<(r[j]-r[i])*(y-r[i+1])/(r[j+1]-r[i+1])+r[i]) inside=!inside;
  }
  return inside;
}
export function contains(f,x,y) {
  const [a,b,c,d]=f.bounds;
  return x>=a&&x<=c&&y>=b&&y<=d&&inRing(f.rings[0],x,y)&&!f.rings.slice(1).some(r=>inRing(r,x,y));
}
function nearby(f,x,y,r) {
  if(f.kind==="building-area" && contains(f,x,y))return true;
  return f.rings.some(path=>{
    for(let i=0;i<path.length;i+=2)if(Math.hypot(x-path[i],y-path[i+1])<=r)return true;
    return false;
  });
}

function signedArea(ring) {
  const x = ring[0], y = ring[1];
  let area = 0;
  for (let i = 2; i < ring.length - 2; i += 2) {
    area += (ring[i] - x) * (ring[i+3] - y) - (ring[i+2] - x) * (ring[i+1] - y);
  }
  return area / 2;
}

function appendBuilding(ctx, feature, surfaceY) {
  for (let q = 0; q < feature.rings.length; q++) {
    const ring = feature.rings[q], step = (feature.directions?.[q] ?? 1) * 2;
    ctx.moveTo(ring[0], surfaceY(ring[0], ring[1]));
    for (let i = step > 0 ? 2 : ring.length - 4; i > 0 && i < ring.length - 2; i += step)
      ctx.lineTo(ring[i], surfaceY(ring[i], ring[i+1]));
    ctx.closePath();
  }
}

export class BuildingTiles extends TerrainTiles {
  constructor(projection,onChange,options={},format=FORMAT,limits=LIMITS) {
    super(projection,onChange,format,{limits,...options});
    this.rendered=[]; this.areaBins = new Map(); this.started=false;
  }
  update(vp,pitch=0) {
    this.rendered=[]; this.areaBins.clear();
    if (!this.started && this.format.levelForWidth(vp.widthKm)>=0) { this.started=true; void this.init(); }
    super.update(vp,pitch);
    for(const [key,t] of this.cache) if(!this.wanted.has(key) && (!this.format.batchFill || this.level < 0)) {
      this.bytes-=t.data.byteLength; this.cache.delete(key); this.evictions++;
    }
  }
  draw(ctx,vp,skip = null) {
    this.rendered=[]; this.areaBins.clear();
    if (vp.widthKm>10 || !vp.surfaceY || !vp.terrainLandAt) return;
    const tiles=[...this.wanted].map(k=>this.cache.get(k)).filter(Boolean);
    const points=vp.widthKm<=3;
    const batchFill = this.format.batchFill;
    // Filter details that occupy less than a few pixels at the neighbourhood view.
    const minPx = batchFill ? Math.max(0.8, 0.8 + 0.23 * (vp.widthKm - 3)) : 0.8;
    const yPad = batchFill ? this.yPad : 4;
    const visible=[];
    for(const tile of tiles)for(const f of tile.data.features) {
      const [a,b,c,d]=f.bounds;
      if(c<vp.x0||a>vp.x1||d<vp.y0-0.2||b>vp.y1+yPad||f.kind==="roof-edge")continue;
      if(f.kind==="building-point"&&!points)continue;
      if(f.kind==="building-area"&&Math.max(c-a,d-b)*vp.s<minPx)continue;
      const x=f.rings[0][0],y=f.rings[0][1];
      if(!vp.terrainLandAt(x,y) || skip?.(f))continue;
      visible.push(f);
    }
    const areas=visible.filter(f=>f.kind==="building-area");
    const bins = this.areaBins;
    for (const area of areas) {
      const [a,b,c,d] = area.bounds;
      for(let x=Math.floor(a/0.1);x<=Math.floor(c/0.1);x++)for(let y=Math.floor(b/0.1);y<=Math.floor(d/0.1);y++) {
        const k=x+":"+y;
        if(!bins.has(k))bins.set(k,[]);
        bins.get(k).push(area);
      }
    }
    ctx.save();
    ctx.fillStyle = batchFill ? "#88745f" : "#b9aa91";
    if (batchFill) {
      // Exterior rings wind the same way and holes wind the other way, so overlapping outlines still fill.
      for (let start = 0; start < areas.length; start += 512) {
        ctx.beginPath();
        for (let i = start; i < Math.min(start + 512, areas.length); i++) appendBuilding(ctx, areas[i], vp.surfaceY);
        ctx.fill();
      }
    } else {
      for (const f of areas) {
        ctx.beginPath();
        appendBuilding(ctx, f, vp.surfaceY);
        ctx.fill("evenodd");
      }
    }
    this.rendered = areas;
    ctx.fillStyle="#8c7761";
    for(const f of visible)if(f.kind==="building-point") {
      const [x,y]=f.rings[0];
      if((bins.get(Math.floor(x/0.1)+":"+Math.floor(y/0.1))||[]).some(a=>contains(a,x,y)))continue; // visual overlap only; source records remain distinct
      const r=1.6/vp.s;
      ctx.beginPath();ctx.arc(x,vp.surfaceY(x,y),r,0,Math.PI*2);ctx.fill();
      this.rendered.push(f);
    }
    ctx.restore();
  }
  overlapsLegacy(x,y,r) {return this.rendered.some(f=>nearby(f,x,y,r));}
  outlineAt(x, y) {
    return this.areaBins.get(Math.floor(x/0.1)+":"+Math.floor(y/0.1))?.findLast(f => contains(f, x, y)) ?? null;
  }
  hit(x,y,scale) {
    const r=3/scale;
    for(let i=this.rendered.length-1;i>=0;i--) {
      const f=this.rendered[i];
      if(f.kind==="building-area"?contains(f,x,y):nearby(f,x,y,r))return f;
    }
    return null;
  }
  stats() {
    const active=[...this.wanted].map(k=>this.cache.get(k)).filter(Boolean);
    return {...super.stats(),active:active.length,payloadBytes:active.reduce((n,t)=>n+t.bytes,0),
      features:active.reduce((n,t)=>n+t.data.features.length,0),vertices:active.reduce((n,t)=>n+t.data.vertices,0),
      drawn:this.rendered.length, drawnVertices:this.rendered.reduce((n,f)=>n+(f.vertices ?? 0),0),
      decodeMs:active.reduce((n,t)=>n+(t.data.decodeMs ?? 0),0)};
  }
}

const OSM_LIMITS = Object.freeze({entries: 12, bytes: 64 * 1024 * 1024, requests: 2});
export function validateHerningIndex(doc, projection) {
  if (doc?.version !== 1 || doc.pilot !== "herning" || doc.source !== "OpenStreetMap contributors" ||
      doc.licence !== "ODbL 1.0" || doc.tileSpanKm !== SPAN ||
      JSON.stringify(doc.projection)!==JSON.stringify(projection) ||
      !Array.isArray(doc.tiles) || doc.tiles.length !== 16) throw Error("Invalid Herning building index");
  const keys=new Set();
  for(const t of doc.tiles) {
    if(!Number.isInteger(t.x)||!Number.isInteger(t.y)||t.x<118||t.x>121||t.y<478||t.y>481||
      t.level!==0||t.key!==`0-${t.x}-${t.y}`||keys.has(t.key)||
      !Number.isInteger(t.features)||t.features<0||t.features>12000||
      !Number.isInteger(t.bytes)||t.bytes<20||t.bytes>2*1024*1024||
      !/^[a-f0-9]{64}$/.test(t.sha256)||t.path!==`tiles/${t.key}-${t.sha256.slice(0,12)}.bin`)
      throw Error("Invalid Herning tile descriptor");
    keys.add(t.key);
  }
  return doc;
}
const OSM_FORMAT={
  root:"terrain/buildings/osm/herning/", validate:validateHerningIndex, decode:decodeBuildingTile,
  levelForWidth:width=>width<=3?0:-1, spacingM:[null],
  fallbackMessage:"Herning building detail could not load. Showing the existing settlements."
};
export class HerningBuildingTiles extends BuildingTiles {
  constructor(projection,onChange,options={}) {
    super(projection,onChange,options,OSM_FORMAT,OSM_LIMITS);
  }
  update(vp,pitch=0) {
    // Do not request the separate database outside its known LAEA extent.
    const inside=vp.x1>=453.12&&vp.x0<=468.48&&vp.y1+4*Math.tan(pitch*Math.PI/180)>=1835.52&&vp.y0-0.2<=1850.88;
    super.update(inside?vp:{...vp,widthKm:Number.MAX_VALUE},pitch);
  }
}

const OVERTURE_FORMAT = {
  root: "terrain/buildings/overture/lillestrom/",
  validate: (doc, projection) => validateLillestromIndex(doc, projection, {
    source: "Overture Maps Foundation buildings", licence: "ODbL 1.0", maxFeatures: 12000, maxBytes: 3 * 1024 * 1024,
  }),
  decode: decodeBuildingTile, levelForWidth: FORMAT.levelForWidth, spacingM: [null],
  batchFill: true,
  fallbackMessage: "Lillestrøm building outlines could not load. Showing the existing buildings and settlements.",
};

class LillestromBuildingTiles extends BuildingTiles {
  constructor(projection, onChange) {
    super(projection, onChange, {}, OVERTURE_FORMAT, {entries: 16, bytes: 112 * 1024 * 1024, requests: 2});
  }
  update(vp, pitch = 0) {
    this.yPad = 4 * Math.tan(pitch * Math.PI / 180);
    super.update(viewIntersectsLillestrom(vp, pitch) ? vp : {...vp, widthKm: Infinity}, pitch);
  }
  covers(building) {
    const [x, y] = building.rings[0];
    if (building.kind === "building-point") return !!this.outlineAt(x, y);
    const [a, b, c, d] = building.bounds;
    const cx = (a + c) / 2, cy = (b + d) / 2;
    if (!contains(building, cx, cy)) return false;
    const outline = this.outlineAt(cx, cy);
    if (!outline) return false;
    // A small intersection at the edge is insufficient to replace a mapped area.
    const ring = building.rings[0];
    let inside = 0;
    for (let i = 0; i < ring.length - 2; i += 2) {
      if (contains(outline, ring[i], ring[i + 1])) inside++;
    }
    return inside * 4 >= ring.length - 2;
  }
}

export class BuildingLayers {
  constructor(projection,onChange) {
    this.n50=new BuildingTiles(projection,onChange);
    this.osm=new HerningBuildingTiles(projection,onChange);
    this.overture = new LillestromBuildingTiles(projection, onChange);
  }
  update(vp,pitch) {
    this.n50.update(vp,pitch);
    this.osm.update(vp,pitch);
    this.overture.update(vp,pitch);
  }
  draw(ctx,vp) {
    this.overture.draw(ctx,vp);
    this.n50.draw(ctx,vp,f => this.overture.covers(f));
    this.osm.draw(ctx,vp);
  }
  hit(x,y,scale) {
    return this.osm.hit(x,y,scale) || this.overture.outlineAt(x,y) || this.n50.hit(x,y,scale);
  }
  overlapsLegacy(x,y,r) {
    return this.n50.overlapsLegacy(x,y,r) || this.osm.overlapsLegacy(x,y,r) || this.overture.overlapsLegacy(x,y,r);
  }
}
