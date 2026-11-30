"""Optional population spatial remainder contract (legacy world files remain supported)."""
from collections import defaultdict

SOURCE_ID = "census_population_2021"

def validate_population_spatial(world, cities, sources):
    """Return errors; absent field means legacy, not zero remainder."""
    spatial = world.get("population_spatial")
    if spatial is None and "population_spatial" not in world:
        return []
    if not isinstance(spatial, dict) or spatial.get("schema") != 1 or spatial.get("weight_year") != 2021 or spatial.get("source") != SOURCE_ID:
        return ["invalid population_spatial schema, weight year or source"]
    if not any(s.get("id") == SOURCE_ID and s.get("license") and s.get("file_count", 0)>0 for s in sources):
        return ["missing census population source receipt"]
    records, ledger = spatial.get("records"), spatial.get("municipal_allocations")
    if not isinstance(records, list) or not isinstance(ledger, list):
        return ["missing records or municipal allocation ledger"]
    owner, county = world["owner"], world["county"]
    ids = [m["geoid"] for m in world["counties"]]
    by_city = {c["id"]:c for c in cities}
    errors = []
    def nonnegative(v):
        return type(v) is int and v >= 0
    totals = defaultdict(int)
    seen = set()
    for row in records:
        if not isinstance(row, dict):
            errors.append("invalid remainder row"); continue
        mid, yr, h, pop, reason = (row.get(k) for k in ("id","year","hex","population","reason"))
        if not isinstance(mid,str) or mid not in by_city or type(yr) is not int or yr not in (2016,2026) or not nonnegative(pop):
            errors.append("invalid remainder identity, year or population"); continue
        if h is None:
            valid = reason in ("outside_frame","no_spatial_weights")
        else:
            valid = nonnegative(h) and h < len(owner)
            if valid:
                valid = ((owner[h] < 0 and reason == "unowned_hex") or
                         (owner[h] >= 0 and 0 <= county[h] < len(ids) and ids[county[h]][:2] != mid[:2] and reason == "different_dominant_country"))
        if not valid:
            errors.append("invalid or double-counted remainder hex"); continue
        key = (mid,yr,h)
        if key in seen:
            errors.append("duplicate remainder record"); continue
        seen.add(key); totals[mid,yr] += pop
    used = set()
    expected = defaultdict(int)
    allocated = defaultdict(int)
    missing = 0
    for row in ledger:
        if not isinstance(row,dict) or not isinstance(row.get("id"),str) or row["id"] not in by_city or row["id"] in used:
            errors.append("invalid or duplicate municipal ledger identity"); continue
        mid = row["id"]; used.add(mid); city = by_city[mid]
        years = row.get("years")
        if not isinstance(years,dict):
            errors.append("missing municipal year ledger"); continue
        for yr in (2016,2026):
            target = city.get("population") if yr==2026 else city.get("pop_series",{}).get(str(yr))
            entry = years.get(str(yr))
            if target is None:
                if yr==2016: missing+=1
                if yr==2026 or entry is not None or totals[mid,yr]:
                    errors.append("invalid missing municipal population")
                continue
            if not isinstance(entry,dict) or not all(nonnegative(entry.get(k)) for k in ("published","allocated_on_owned_hexes","spatial_remainder")):
                errors.append("invalid municipal allocation"); continue
            base, rem = entry["allocated_on_owned_hexes"], entry["spatial_remainder"]
            if entry["published"] != target or base+rem != target or rem != totals[mid,yr]:
                errors.append("municipality population not conserved")
            expected[mid[:2],yr] += target
            allocated[mid[:2],yr] += base
    if used != set(by_city): errors.append("municipal ledger coverage mismatch")
    if spatial.get("historical_missing_municipalities") != missing: errors.append("historical missing count mismatch")
    for yr,key in ((2026,"pop"),(2016,"pop_2016")):
        vals=world.get(key)
        if not isinstance(vals,list) or len(vals)!=len(owner):
            errors.append("population array length mismatch"); continue
        by_country=defaultdict(int)
        for h,v in enumerate(vals):
            if not nonnegative(v) or (owner[h]<0 and v!=0):
                errors.append("invalid base population"); continue
            if owner[h]>=0:
                if not 0<=county[h]<len(ids): errors.append("invalid owned municipality")
                else: by_country[ids[county[h]][:2]]+=v
        for cc in ("NO","SE","DK"):
            if by_country[cc]!=allocated[cc,yr] or by_country[cc]+sum(v for (mid,y),v in totals.items() if mid.startswith(cc+"-") and y==yr)!=expected[cc,yr]:
                errors.append("country population not conserved")
    return sorted(set(errors))
