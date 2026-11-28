// Shared geographic surface interface for terrain meshes and future surface layers.
// Horizontal coordinates use the app's Nordic LAEA map frame in kilometres; heights are metres.
export const SURFACE_CONTRACT_VERSION = 2;
export const SURFACE_KIND = Object.freeze({
  LAND: "land", WATER: "water", UNKNOWN: "unknown", OUTSIDE: "outside",
});
export const SURFACE_LOD_LIMITS_KM = Object.freeze([100, 30, 10, 2]);
export const SURFACE_LOD = Object.freeze({
  OVERVIEW: "overview",
  REGIONAL: "regional",
  LOCAL: "local",
  NEIGHBOURHOOD: "neighbourhood",
  CLOSE: "close",
});

export function physicalLodForWidth(widthKm) {
  if (!Number.isFinite(widthKm) || widthKm <= 0) return SURFACE_LOD.OVERVIEW;
  if (widthKm > 100) return SURFACE_LOD.OVERVIEW;
  if (widthKm > 30) return SURFACE_LOD.REGIONAL;
  if (widthKm > 10) return SURFACE_LOD.LOCAL;
  if (widthKm > 2) return SURFACE_LOD.NEIGHBOURHOOD;
  return SURFACE_LOD.CLOSE;
}

// Keep the finest published terrain level at 30 m. Close views do not imply finer source data.
export function terrainLevelForWidth(widthKm) {
  if (!Number.isFinite(widthKm) || widthKm <= 0 || widthKm > 100) return -1;
  if (widthKm > 30) return 0;
  if (widthKm > 10) return 1;
  return 2;
}

export function legacySettlementRadiusKm(hexRadiusKm, scale, maxRadiusPx = 18) {
  if (!(hexRadiusKm > 0) || !(scale > 0) || !(maxRadiusPx > 0)) return 0;
  return Math.min(hexRadiusKm, maxRadiusPx / scale);
}

export function legacySettlementPosition(city, hexCenter, close = false) {
  if (close && Number.isFinite(city?.x) && Number.isFinite(city?.y)) return [city.x, city.y];
  return [hexCenter.x, hexCenter.y];
}

export function canPlaceLegacySettlement(cell, water) {
  return Number.isInteger(cell) && cell >= 0 && water?.[cell] === 0;
}

export function createSurfaceContract({ projection, widthKm, sample, project }) {
  if (typeof sample !== "function" || typeof project !== "function") {
    throw new TypeError("surface contract requires sample(x, y) and project(x, y, elevationM)");
  }
  const contract = {
    version: SURFACE_CONTRACT_VERSION,
    projection: projection ?? null,
    horizontalUnit: "km",
    verticalUnit: "m",
    widthKm,
    lod: physicalLodForWidth(widthKm),
    sample: (x, y) => surfaceSample(x, y, sample(x, y)),
    project(x, y, elevationM) {
      const value = Number.isFinite(elevationM) ? null : sample(x, y);
      const z = Number.isFinite(elevationM) ? elevationM : (value?.renderElevationM ?? value?.elevationM ?? 0);
      return project(x, y, z);
    },
  };
  return Object.freeze(contract);
}

export function surfaceSample(x, y, value) {
  const finite = (n) => Number.isFinite(n) ? n : null;
  const kind = value?.kind ?? (typeof value?.water === "boolean"
    ? (value.water ? SURFACE_KIND.WATER : SURFACE_KIND.LAND) : SURFACE_KIND.UNKNOWN);
  return {
    x: finite(x), y: finite(y), kind,
    water: kind === SURFACE_KIND.UNKNOWN ? null : kind !== SURFACE_KIND.LAND,
    elevationM: finite(value?.elevationM),
    renderElevationM: finite(value?.renderElevationM ?? value?.elevationM),
    normal: value?.normal ?? null,
    slopeDegrees: value?.normal ? Math.atan2(Math.hypot(value.normal[0], value.normal[1]), value.normal[2]) * 180 / Math.PI : null,
    coverage: Math.min(1, Math.max(0, finite(value?.coverage) ?? 0)),
    elevationSource: value?.elevationSource ?? null,
    elevationResolutionM: finite(value?.elevationResolutionM),
    elevationCoarsestResolutionM: finite(value?.elevationCoarsestResolutionM),
    geometry: value?.geometry ?? null,
    meshResolutionM: finite(value?.meshResolutionM),
    classificationSource: value?.classificationSource ?? null,
    classificationCoverage: value?.classificationCoverage ?? 0,
    waterType: value?.waterType ?? null,
    classificationResolutionM: finite(value?.classificationResolutionM),
    landCover: value?.landCover ?? null,
    coverObservation: value?.coverObservation ?? null,
    material: value?.material ?? null,
    reliefResolutionM: finite(value?.reliefResolutionM),
  };
}
