// D06: N50 building areas and points, OSM outlines and Overture footprints.
import { TerrainTiles } from "./elevation-tiles.js";

const SPAN = 3.84, MAX_RAW = 8 * 1024 * 1024;
const LIMITS = Object.freeze({ entries: 16, bytes: 32 * 1024 * 1024, requests: 2 });
const KINDS = new Map([["building-area","Polygon"],["building-point","Point"],["roof-edge","LineString"]]);
const OSLO_N50_TILES = [154, 370, 162, 376];
const LOCAL_N50_TILES = {bergen: [77, 349, 81, 353], eidfjord: [102, 351, 106, 355], alesund: [97, 291, 101, 295]};
export const LOCAL_N50_BOUNDS = Object.fromEntries(Object.entries(LOCAL_N50_TILES)
  .map(([pilot, bounds]) => [pilot, bounds.map(tile => tile * SPAN)]));

export function validateBuildingIndex(doc, projection, grid = OSLO_N50_TILES) {
  const [x0, y0, x1, y1] = grid;
  if (doc?.version !== 1 || doc.source !== "Kartverket N50 Kartdata" ||
      doc.licence !== "CC BY 4.0" || doc.tileSpanKm !== SPAN ||
      JSON.stringify(doc.projection) !== JSON.stringify(projection) ||
      !Array.isArray(doc.tiles) || doc.tiles.length > (x1 - x0) * (y1 - y0)) throw Error("Invalid N50 building index");
  const keys = new Set();
  for (const t of doc.tiles) {
    if (!Number.isInteger(t.x) || !Number.isInteger(t.y) || t.x < x0 || t.x >= x1 ||
        t.y < y0 || t.y >= y1 || t.level !== 0 || t.key !== `0-${t.x}-${t.y}` ||
        keys.has(t.key) || !Number.isInteger(t.features) || t.features < 0 || t.features > 12000 ||
        !Number.isInteger(t.bytes) || t.bytes < 20 || t.bytes > 512 * 1024 ||
        !/^[a-f0-9]{64}$/.test(t.sha256) || t.path !== `tiles/${t.key}-${t.sha256.slice(0,12)}.bin`)
      throw Error("Invalid building tile descriptor");
    keys.add(t.key);
  }
  return doc;
}

export async function boundedGunzip(buffer, cap = MAX_RAW) {
  const reader = new Blob([buffer]).stream().pipeThrough(new DecompressionStream("gzip")).getReader();
  const chunks = [];
  let size = 0;
  try {
    for (;;) {
      const {value, done} = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > cap) throw Error("Oversized building tile");
      chunks.push(value);
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
  const raw = new Uint8Array(size);
  let pos = 0;
  for (const chunk of chunks) { raw.set(chunk, pos); pos += chunk.byteLength; }
  return raw;
}

export async function decodeBuildingTile(buffer, t, index) {
  const osm = index.source === "OpenStreetMap contributors";
  const overture = index.source === "Overture Maps Foundation buildings";
  const provider = osm ? "osm" : overture ? "overture" : "n50";
  if (buffer.byteLength !== t.bytes) throw Error("Incomplete building tile");
  const raw = await boundedGunzip(buffer, osm || overture ? 16 * 1024 * 1024 : MAX_RAW);
  const doc = JSON.parse(new TextDecoder("utf-8", {fatal:true}).decode(raw));
  if (doc.version !== 1 || doc.key !== t.key || !Array.isArray(doc.features) || doc.features.length !== t.features)
    throw Error("Invalid building tile payload");
  const features = [];
  const p = index.projection;
  let vertices = 0;
  for (const f of doc.features) {
    if (osm || overture ? f.kind !== "building-area" : !KINDS.has(f.kind)) continue;
    const g = f.geometry;
    if (g?.type !== KINDS.get(f.kind) || typeof f.id !== "string" || !f.id ||
        !Number.isInteger(f.part) || f.part < 0) throw Error("Invalid building feature");
    let sourceClass = f.sourceClass;
    let representation = f.kind;
    if (overture) {
      if (f.attrs?.kind !== "building-area" || typeof f.attrs.sourceId !== "string" ||
          !f.attrs.sourceId.startsWith("overture:building-area:") ||
          !f.id.startsWith(f.attrs.sourceId + ":")) throw Error("Invalid Overture footprint");
      sourceClass = "building";
      representation = "mapped-footprint";
    } else if (osm) {
      if (!f.id.startsWith("osm:") || f.attrs?.kind !== "building-area" ||
          typeof f.attrs.building !== "string") throw Error("Invalid OSM outline");
      sourceClass = f.attrs.building;
      representation = "mapped-outline";
    } else if (sourceClass !== (f.kind === "roof-edge" ? "Takkant" : "Bygning")) {
      throw Error("Invalid N50 building class");
    }
    const paths = g.type === "Point" ? [[g.coordinates]] : g.type === "LineString" ? [g.coordinates] : g.coordinates;
    if (!Array.isArray(paths) || !paths.length) throw Error("Missing building coordinates");
    const bounds = [Infinity,Infinity,-Infinity,-Infinity];
    const rings = paths.map(path => {
      if (!Array.isArray(path) || path.length < (g.type === "Polygon" ? 4 : g.type === "LineString" ? 2 : 1))
        throw Error("Incomplete building geometry");
      const out = new Float64Array(path.length * 2);
      for (let i=0;i<path.length;i++) {
        const xy = path[i];
        if (!Array.isArray(xy) || xy.length !== 2 || !xy.every(Number.isFinite)) throw Error("Invalid building coordinate");
        const x = xy[0]/1000-p.x0_km, y = p.y1_km-xy[1]/1000;
        if (x<t.x*SPAN-1e-6 || x>(t.x+1)*SPAN+1e-6 || y<t.y*SPAN-1e-6 || y>(t.y+1)*SPAN+1e-6)
          throw Error("Building outside tile");
        out.set([x,y],i*2);
        bounds[0]=Math.min(bounds[0],x); bounds[1]=Math.min(bounds[1],y);
        bounds[2]=Math.max(bounds[2],x); bounds[3]=Math.max(bounds[3],y);
      }
      if (g.type==="Polygon" && (out[0]!==out[out.length-2] || out[1]!==out[out.length-1]))
        throw Error("Unclosed building ring");
      vertices += path.length;
      return out;
    });
    const reverse = overture ? rings.map((ring, i) => (signedArea(ring) > 0) !== (i === 0)) : null;
    features.push({id:f.id,part:f.part,kind:f.kind,provider,representation,sourceClass,rings,bounds,reverse,attrs:f.attrs});
  }
  // Retained typed-array bytes + conservative allowance for parsed attributes and objects.
  // This is a cache accounting estimate, not a browser heap measurement.
  return {features,vertices,byteLength:raw.byteLength+vertices*16+features.length*256};
}

const FORMAT = {
  root:"terrain/buildings/n50/", validate:validateBuildingIndex, decode:decodeBuildingTile,
  levelForWidth:width=>width<=10 ? 0 : -1, spacingM:[null],
  fallbackMessage:"Building detail could not load. Showing the existing settlements."
};

function localN50Format(pilot) {
  const bounds = LOCAL_N50_TILES[pilot];
  const [west, north, east, south] = bounds;
  const count = (east - west) * (south - north);
  return {
    ...FORMAT, root: `terrain/buildings/n50/${pilot}/`,
    validate(doc, projection) {
      if (doc?.pilot !== pilot || doc.tiles?.length !== count || doc.tileCount !== count) throw Error(`Invalid ${pilot} building index`);
      return validateBuildingIndex(doc, projection, bounds);
    },
  };
}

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
  const x=ring[0], y=ring[1];
  let twiceArea=0;
  for (let i=2;i<ring.length-2;i+=2) {
    twiceArea+=(ring[i]-x)*(ring[i+3]-y)-(ring[i+2]-x)*(ring[i+1]-y);
  }
  return twiceArea;
}

function appendOutline(ctx,feature,surfaceY,normalize) {
  for (const [index,ring] of feature.rings.entries()) {
    const reverse=normalize && feature.reverse?.[index];
    ctx.moveTo(ring[0],surfaceY(ring[0],ring[1]));
    for (let i=reverse?ring.length-4:2;i>0&&i<ring.length-2;i+=reverse?-2:2) {
      ctx.lineTo(ring[i],surfaceY(ring[i],ring[i+1]));
    }
    // Canvas closes open subpaths when filling the batch.
    if (!normalize) ctx.closePath();
  }
}

export class BuildingTiles extends TerrainTiles {
  constructor(projection,onChange,options={},format=FORMAT,limits=LIMITS) {
    super(projection,onChange,format,{limits,...options});
    this.rendered=[]; this.areaBins=new Map(); this.started=false;
  }
  update(vp,pitch=0,tileFilter=null) {
    this.rendered=[];
    this.areaBins.clear();
    if (!this.started && this.format.levelForWidth(vp.widthKm)>=0) { this.started=true; void this.init(); }
    super.update(vp,pitch,tileFilter);
    // Keep tiles inside a bounded pilot warm while a drag moves them off screen.
    for(const [key,t] of this.cache) if(!this.wanted.has(key) && !tileFilter?.(t)) {
      this.bytes-=t.data.byteLength; this.cache.delete(key); this.evictions++;
    }
  }
  draw(ctx,vp,covered=null) {
    this.rendered=[];
    this.areaBins.clear();
    if (vp.widthKm>10 || !vp.surfaceY || !vp.terrainLandAt) return;
    const tiles=[...this.wanted].map(k=>this.cache.get(k)).filter(Boolean);
    const points=vp.widthKm<=3;
    const visible=[];
    for(const tile of tiles)for(const f of tile.data.features) {
      const [a,b,c,d]=f.bounds;
      if(c<vp.x0||a>vp.x1||d<vp.y0-0.2||b>vp.y1+(this.renderPadKm ?? 4)||f.kind==="roof-edge")continue;
      if(f.kind==="building-point"&&!points)continue;
      if(f.kind==="building-area"&&Math.max(c-a,d-b)*vp.s<(this.minOutlinePx ?? 0.8))continue;
      const x=f.rings[0][0],y=f.rings[0][1];
      if(!vp.terrainLandAt(x,y)||covered?.(f))continue;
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
    ctx.fillStyle=this.format.areaFill ?? "#b9aa91";
    if (this.format.batchFill) {
      // Nonzero winding preserves holes and joins overlapping outlines within a batch.
      for (let start=0; start<areas.length; start+=512) {
        ctx.beginPath();
        const end=Math.min(start+512,areas.length);
        for (let i=start;i<end;i++) appendOutline(ctx,areas[i],vp.surfaceY,true);
        ctx.fill();
      }
    } else {
      for (const f of areas) {
        ctx.beginPath();
        appendOutline(ctx,f,vp.surfaceY,false);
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
  outlineAt(x,y) {
    return this.areaBins.get(Math.floor(x/0.1)+":"+Math.floor(y/0.1))?.findLast(f=>contains(f,x,y)) ?? null;
  }
  hit(x,y,scale) {
    if (this.format.batchFill) return this.outlineAt(x,y);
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
      drawn:this.rendered.length};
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
export const OVERTURE_MAX_WIDTH_KM = 2.1;
const OVERTURE_LIMITS = Object.freeze({entries:4, bytes:64*1024*1024, requests:1});
const LILLESTROM_LIMITS = Object.freeze({...OVERTURE_LIMITS, entries:16});
const LILLESTROM_WIDTH_KM = 10;
const LILLESTROM_BOUNDS = [606.72, 1424.64, 622.08, 1440];
const isLillestromTile = ({x,y}) => x>=158 && x<=161 && y>=371 && y<=374;
const OVERTURE_SPECS = {
  aurland: {count:16, bounds:[407.04,1297.92,422.4,1313.28]},
  "oslo-lillestrom": {count:48, bounds:[591.36,1420.8,622.08,1443.84]}
};
export function validateOvertureIndex(doc, projection, pilot) {
  const spec = OVERTURE_SPECS[pilot];
  if (!spec || doc?.version !== 1 || doc.source !== "Overture Maps Foundation buildings" ||
      doc.licence !== "ODbL 1.0" || doc.snapshot !== "2026-11-18.0" ||
      doc.pilot !== pilot || doc.tileSpanKm !== SPAN ||
      JSON.stringify(doc.projection) !== JSON.stringify(projection) ||
      !Array.isArray(doc.tiles) || doc.tiles.length !== spec.count || doc.tileCount !== spec.count ||
      !Array.isArray(doc.boundsMapKm) || doc.boundsMapKm.length !== 4 ||
      doc.boundsMapKm.some((v,i) => !Number.isFinite(v) || Math.abs(v-spec.bounds[i]) > 1e-6))
    throw Error("Invalid Overture index");
  const keys = new Set();
  const [x0,y0,x1,y1] = spec.bounds;
  for (const t of doc.tiles) {
    if (!Number.isInteger(t.x) || !Number.isInteger(t.y) ||
        t.x*SPAN < x0-1e-6 || (t.x+1)*SPAN > x1+1e-6 ||
        t.y*SPAN < y0-1e-6 || (t.y+1)*SPAN > y1+1e-6 ||
        t.level !== 0 || t.key !== `0-${t.x}-${t.y}` || keys.has(t.key) ||
        !Number.isInteger(t.features) || t.features < 0 || t.features > 20000 ||
        !Number.isInteger(t.bytes) || t.bytes < 20 || t.bytes > 2*1024*1024 ||
        !/^[a-f0-9]{64}$/.test(t.sha256) || t.path !== `tiles/${t.key}-${t.sha256.slice(0,12)}.bin`)
      throw Error("Invalid Overture tile");
    keys.add(t.key);
  }
  return doc;
}
export class OvertureBuildingTiles extends BuildingTiles {
  constructor(projection,onChange,pilot) {
    super(projection,onChange,{}, {
      root:`terrain/buildings/overture/${pilot}/`, validate:(d,p)=>validateOvertureIndex(d,p,pilot),
      decode:decodeBuildingTile, levelForWidth:w=>w<=(pilot==="oslo-lillestrom"?LILLESTROM_WIDTH_KM:OVERTURE_MAX_WIDTH_KM)?0:-1,
      spacingM:[null], batchFill:pilot==="oslo-lillestrom",
      areaFill:"#dfcdb1", fallbackMessage:"Overture footprints could not load. Showing the existing map."
    },OVERTURE_LIMITS);
    this.pilot = pilot;
  }
  update(vp,pitch=0) {
    const [a,b,c,d] = OVERTURE_SPECS[this.pilot].bounds;
    const inside = vp.x1>=a && vp.x0<=c && vp.y1+4*Math.tan(pitch*Math.PI/180)>=b && vp.y0-.2<=d;
    const [x,y] = vp.cameraCenterKm ?? [(vp.x0+vp.x1)/2,(vp.y0+vp.y1)/2];
    const [west,north,east,south] = LILLESTROM_BOUNDS;
    this.wideLillestrom = this.pilot==="oslo-lillestrom" && vp.widthKm>OVERTURE_MAX_WIDTH_KM &&
      vp.widthKm<=LILLESTROM_WIDTH_KM && x>=west && x<=east && y>=north && y<=south;
    this.eligible = inside && (vp.widthKm<=OVERTURE_MAX_WIDTH_KM || this.wideLillestrom);
    this.limits = this.wideLillestrom ? LILLESTROM_LIMITS : OVERTURE_LIMITS;
    this.minOutlinePx = this.wideLillestrom ? Math.max(0.8,0.8+0.45*(vp.widthKm-3)) : 0.8;
    this.renderPadKm = 4*Math.tan(pitch*Math.PI/180);
    // The tile loader treats a non-finite width as missing and derives it from the viewport.
    super.update(this.eligible ? vp : {...vp,widthKm:Number.MAX_VALUE},pitch,this.wideLillestrom?isLillestromTile:null);
  }
  draw(ctx,vp) {
    super.draw(ctx,vp.widthKm<=OVERTURE_MAX_WIDTH_KM || this.wideLillestrom ? vp : {...vp,widthKm:Infinity});
  }
  covers(building) {
    const ring = building.rings[0];
    if (building.kind==="building-point") return !!this.outlineAt(ring[0],ring[1]);
    const [a,b,c,d] = building.bounds, x=(a+c)/2, y=(b+d)/2;
    const outline = this.outlineAt(x,y);
    if (!outline || !contains(building,x,y)) return false;
    let matches=0;
    for (let i=0;i<ring.length-2;i+=2) {
      if (contains(outline,(x+ring[i])/2,(y+ring[i+1])/2)) matches++;
    }
    return matches*4 >= ring.length-2;
  }
}
export class BuildingLayers {
  constructor(projection,onChange) {
    this.n50=new BuildingTiles(projection,onChange);
    this.localN50 = new Map(Object.keys(LOCAL_N50_TILES)
      .map(pilot => [pilot, new BuildingTiles(projection,onChange,{},localN50Format(pilot))]));
    this.osm=new HerningBuildingTiles(projection,onChange);
    this.overtureAurland=new OvertureBuildingTiles(projection,onChange,"aurland");
    this.overtureOslo=new OvertureBuildingTiles(projection,onChange,"oslo-lillestrom");
    this.overtureOsloEnabled=false;
  }
  update(vp,pitch) {
    this.n50.update(vp,pitch);
    for (const [pilot, tiles] of this.localN50) {
      const [west,north,east,south] = LOCAL_N50_BOUNDS[pilot];
      const inside = vp.x1 >= west && vp.x0 <= east && vp.y1 + 4 * Math.tan(pitch * Math.PI / 180) >= north && vp.y0 - 0.2 <= south;
      tiles.update(inside ? vp : {...vp,widthKm:Infinity},pitch);
    }
    this.osm.update(vp,pitch);
    this.overtureAurland.update(vp,pitch);
    this.overtureOslo.update(this.overtureOsloEnabled ? vp : {...vp,widthKm:Infinity},pitch);
  }
  draw(ctx,vp) {
    const oslo = this.overtureOslo;
    oslo.draw(ctx,this.overtureOsloEnabled ? vp : {...vp,widthKm:Infinity});
    this.n50.draw(ctx,vp,oslo.rendered.length ? f=>oslo.covers(f) : null);
    for (const tiles of this.localN50.values()) tiles.draw(ctx,vp);
    this.osm.draw(ctx,vp);
    this.overtureAurland.draw(ctx,vp);
  }
  hit(x,y,scale) {
    const first = this.overtureOslo.hit(x,y,scale)||this.overtureAurland.hit(x,y,scale)||this.osm.hit(x,y,scale)||this.n50.hit(x,y,scale);
    if (first) return first;
    for (const tiles of this.localN50.values()) {
      const match = tiles.hit(x,y,scale);
      if (match) return match;
    }
    return null;
  }
  overlapsLegacy(x,y,r) {
    if (this.n50.overlapsLegacy(x,y,r)||this.osm.overlapsLegacy(x,y,r)||this.overtureAurland.overlapsLegacy(x,y,r)||this.overtureOslo.overlapsLegacy(x,y,r)) return true;
    for (const tiles of this.localN50.values()) if (tiles.overlapsLegacy(x,y,r)) return true;
    return false;
  }
}
