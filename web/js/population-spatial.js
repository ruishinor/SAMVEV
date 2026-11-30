// Additive spatial remainder, independent of terrain ownership. Legacy files return null.
export function preparePopulationSpatial(world) {
  const p = world.population_spatial;
  if (!p || p.schema !== 1 || !Array.isArray(p.records)) return null;
  const byHex = new Map(), byMunicipality = new Map();
  let total = 0, unlocated = 0;
  for (const r of p.records) {
    if (r.year !== 2026 || !Number.isSafeInteger(r.population) || r.population <= 0) continue;
    total += r.population;
    byMunicipality.set(r.id, (byMunicipality.get(r.id) || 0) + r.population);
    if (r.hex === null) unlocated += r.population;
    else if (Number.isInteger(r.hex) && r.hex >= 0 && r.hex < world.owner.length)
      byHex.set(r.hex, (byHex.get(r.hex) || 0) + r.population);
  }
  return {total, unlocated, byHex, byMunicipality, weightYear:p.weight_year};
}
