# Data contracts (web/data)

All files are plain JSON written by `python -m pipeline build`. Missing values are `null` (never 0). Map coordinates are
km in the Nordic LAEA frame described in `world.json.projection` (x right, y down).

| File | Shape (main keys) |
|---|---|
| `world.json` | `grid {radius, cols, rows}`, `width`, `height`, `projection {proj4, x0_km, y1_km}`; per-cell arrays: `owner` (−1 water, −2 foreign land, ≥0 index into `states`), `county` (index into `counties` = municipalities, −1 none), `elev` (m; water: depth class), `elev_max`, `water` (0 land, 1 ocean, 2 coast, 3 lake), `relief` (0–3), `cover` (id in `tables.cover`), `pct {forest, crop, pasture, grass, shrub, wetland, developed, heath, bare, ice}` (% of land cells), `tcd` (% tree cover), `pop` / `pop_2016` (dasymetric estimates); `tables {water, relief, cover, notes}`, `states` (regions: `{fips, abbr, name, short, country}`), `countries`, `counties` (`{geoid, name, region}`), `rivers [{name, rank, pts}]`, `lakes`, `seas`. |
| `cities.json` | one record per municipality, sorted by banner prominence: `id` (NO-0301…), `name`, `full`, `country`, `states [region id]`, `capital`, `place`/`anchor` (main settlement and how it was found), `x`, `y`, `lon`, `lat`, `cell`, `population`, `pop_series {year: n}`, `growth`, `growth_years`, `land_km2`, `density`, `age`, `share_65plus`, `share_0_19`, `jobs {group: n}`, `jobs_detail`, `jobs_partial`, `jobs_total`, `jobs_per_100`, `yields {food, production, gold, science, culture, welfare}`, `yields_partial`, `yields_estimated`, `gdp`, `gdp_year`, `gdp_region(_name)`, `income`, `income_currency`, `income_index`, `lq`, `specialisations [{group, lq, jobs, label, partial}]`, `type {label, color, group, rule}`, `footprint [cells]`, `regional_centre`, `prominence`, `nearest_bigger_km`, `ranks`, `peers`. |
| `states.json` | one per region (same order as `world.states`): sums of its municipalities plus `land` cover shares, `hexes`, `ranks`. |
| `nation.json` | `nation` (Scandinavian totals), `countries {NO, SE, DK}`, `yields` (definitions), `industries`, `lq_rule`, `extra_regio`, `fx`, `ppp`, `electricity`, `banner_floors`, vintages. |
| `lenses.json` | `groups`, `lenses [{id, group, name, unit, format, scale, domain, ramp, higher_is, source, resolution, description, note, categories?, values}]`; `packed: "owned"` → `values[k]` belongs to the k-th cell with `owner ≥ 0`. |
| `resources.json` | `types [{id, name, category, unit, source, description}]`, `items [{type, name, x, y, cell, value, detail, country, state, cbsa (municipality id)}]`, `summary`. |
| `infrastructure.json` | `roads [[a, b, class, name]]`, `rail [[a, b, tier]]` (hex links), `ferries [{name, pts, seasonal}]`, `ports [...]`, `airports [...]`, `rules`, `vintage`. |
| `wonders.json` | `rules [{id, kind, text}]`, `wonders [{id, name, kind, category, rule, rank, motif, metrics, x, y, cell, county, state}]`. |
| `sources.json` | the source registry with licence, publisher, description and every downloaded file (URL, SHA-256, bytes, retrieval time, via). |
| `climate.json` | WMO `period` and `archive_version`, source and licence, `stations [{id, country, name, lat, lon, elevation_m, temperature_c[12], precipitation_mm[12], annual_temperature_c, annual_precipitation_mm, temperature_years[13], precipitation_years[13], source_url, sha256, retrieved}]`. Year counts follow Jan–Dec and then annual. Each value belongs to one station. |

### Climate stations

The 48 station CSVs come from [WMO submissions in NOAA NCEI archive 0253808, version 6.6](https://www.ncei.noaa.gov/data/oceans/archive/arc0216/0253808/6.6/data/0-data/Region-6-WMO-Normals-9120/). The [archive record lists CC0 1.0](https://catalog.data.gov/dataset/wmo-climatological-standard-normals-for-1991-2020-ncei-accession-0253808). The app credits MET Norway, SMHI and DMI at each station. Temperature is parameter 5 (mean, °C) and precipitation is parameter 1 (monthly or annual total, mm). Annual values come from the annual field. Counts below 24 years hide the corresponding figure, and a blank count stays unknown.

Place profiles choose the closest sampled station in the same country within 100 km for each measurement. Distances start at the mapped settlement. Region panels use the largest municipality as a named reference. The map shows station locations.

To update this dataset alone, run `python -m pipeline fetch climate_normals`, `python -m pipeline process climate_normals --strict`, then `python -m pipeline build climate`.

## Added in v0.2

| File / field | Meaning |
|---|---|
| `cities[].pop_series` | population by year; `null` = not available (never 0) |
| `cities[].pop_terr` | territory code per year: `0` = today's boundaries, `k > 0` = another territory described in `pop_terr_notes[k]`, `null` = no value. Two years are comparable only with equal, non-null codes. |
| `cities[].pop_status` | years that are not plain observations: `"boundary"` (agency could not reconstruct), `"missing"` |
| `cities[].pop_breaks` | `[{rule R1/R2/R3, kind, years, related, terr, note, source}]` — the source and rule for each boundary break |
| `cities[].pop_review` | unexplained one-year changes above 6 % (`[{years, change}]`), shown as a caution |
| `cities[].growth`, `growth_note` | 2016–26 change on one territory, else `null` with the reason |
| `cities[].yields_hi`, `jobs_unallocated` | upper bounds for lower-bound yields; jobs in suppressed cells |
| `cities[].rank_range` | `{yield: [best, worst]}` where suppression makes the exact rank uncertain |
| `cities[].gdp_method`, `gdp_concept`, `gdp_jobshare` | `"sector"` or `"jobs"`; the regional accounting concept; the plain job-share alternative |
| `states[].pop_basis`, `pop_coverage` | per year `"published"` / `"sum"` / `null`, and the share of today's population that could be summed where not available |
| `nation.{nation,countries}.pop_series_source`, `population_published`, `yields_published` | agency national series and exact national yields |
| `nation.gdp_label`, `gdp_components`, `gdp_allocation`, `income_definitions` | what the economic figures are |
| `lenses[].muni_values` | one value per municipality id for municipal/regional lenses (polygon colouring) |
| `munis.json` | municipal polygons: `scale` (km per unit), `levels` (simplification, km), `features [{id, bbox, area_km2, label, rings, r1, r2}]`, rings delta-encoded |
| `borders.json` | internal borders without coastline: `country`, `region`, `municipality` line lists (delta-encoded) |
| `coast.json` | shore lines traced from the relief land mask |
| `relief/index.json` | relief image levels (`L0` 1 km whole image, `L1` 0.5 km tiles), `gray` (Analyze), `sea`, `hex_fallback` (land hexes with no 1 km data), `sha256` |
| `terrain/index.json` | optional elevation pilot: shared projection, Copernicus GLO-30 surface-model source and attribution, 3.84 km tile span, nested 480/120/30 m grids, coverage bounds and checksummed little-endian height tiles. The browser uses 480 m tiles for views over 30 and up to 100 km wide, 120 m for views over 10 and up to 30 km, and 30 m at 10 km and closer. A 100,000-vertex cap can make the rendered mesh coarser than its source tiles. |

## Added in v0.5

| Field | Meaning |
|---|---|
| `uplinks.json → cameras[]` | `{id (provider prefix + provider key, stable), name (NordicCiv's short name), cat, provider, provider_name? (operator pages), url (https viewing page on the provider's host), lat, lon (WGS 84 as listed), x, y (map km), cell, muni, country, pos ("published" / "place"), place? {qid, label}, verified (page-check date), assigned? {method, distance_m}}` — nothing else: no stream, image or token fields (checked) |
| `uplinks.json → categories`, `providers` | category labels; provider name, home page and note |
| `uplinks.json → policy`, `meaning`, `sources` | inclusion/exclusion rules, position and duplicate rules, no-live-claim wording, page-check meaning, absence caveat; raw listing URLs with retrieval time and SHA-256; attribution; the OSIRIS reference note |
| `version.json` | `{version}`: the repository's `VERSION`, for the opening screen (`pipeline/build/version.py`; `check` fails if they differ) |
| `uplinks.json → munis{}`, `totals`, `left_out_unverified` | per municipality `n` and camera `ids`; totals by country, category and provider, place positions, nearest-outline assignments; cameras left out for a failed or stale page check |

## Added in v0.4

| File / field | Meaning |
|---|---|
| `shelters.json → source` | authority, dataset, licence (NLOD 1.0) and attribution, WFS request, DSB extraction date, retrieval time, SHA-256, `number_matched` |
| `shelters.json → coverage` | `{NO: integrated, SE/DK: not_integrated + reason}`: missing coverage is never zero |
| `shelters.json → meaning`, `rules` | the wording for capacity, public vs private, absence, residents; municipality and position rules |
| `shelters.json → shelters[]` | `{id (DSB lokalId), room, places (int ≥ 0, or null = not stated), address (as published), lat, lon (ETRS89), x, y (map km), cell, muni, assigned?: {method, distance_m}}` |
| `shelters.json → munis{}`, `regions{}` | per municipality / county: `n`, `places`, `zero`, `missing`, `anchor` (mean of members' true positions, for group symbols only) |
| `shelters.json → totals` | `shelters`, `places`, `munis_with`, `munis_no`, `assigned_nearest` |
| `lenses.json → shelter_places` | category lens, municipality resolution: 0 = no public shelter in the register, 1–4 = registered-place bands; SE/DK null |

## Changed or added in v0.3

| File / field | Meaning |
|---|---|
| `cities[].ranks`, `states[].ranks` | competition ranks (1 = largest, equal values share a rank) among the areas with a value (was: sorted position) |
| `cities[].rank_range`, `states[].rank_range` | possible-rank interval `[best, worst]` for the published bounds, only where `best ≠ worst`; always contains `ranks` |
| `states[].yields_hi`, `nation.*.yields_hi` | upper bounds summed from the members (members are independent) |
| `nation.rank_of` | `{municipalities: {key: n}, regions: {key: n}}` — the size of each comparison population ("of N") |
| `nation.ranking` | the ranking convention in one sentence (shown in the Almanac) |
| `cities[].jobs_detail.L`, `["68-75"]`, `["77-82"]` | real-estate jobs (SE, DK) and Norway's two L–N divisions, used by the output key |
| `cities[].pop_adjustments` | recorded boundary adjustments that are not breaks, and the agency's own table notes: `[{year, change, national, note, sources}]` |
| `nation.gdp_fallbacks` | per region, value added shared by total jobs because no municipality has a job in that industry (`value_added` in the source unit, `share_of_region`) |
| `nation.gdp_sensitivity` | per alternative key and country: `n`, `over_1pct`, `over_5pct`, `median_abs`, `p95_abs`, `max`, `max_name` |
| `relief/cover/{A,B,C}_{x}_{y}.webp`, `relief/index.json → cover` | 1 km land-cover masks for the illustration layer, 16 levels, three per image: A conifer, broadleaf, farmland; B rock, mire, heath; C built-up |

## Historical CORINE land cover

`lenses.json.land_history` contains the paired observation years (1990, 2018), pinned upstream revision, tile paths, Git blob IDs and SHA-256 hashes. `paired_cells` and each group's `gain` / `loss` arrays use the existing owned-hex packing. Forest classes are 23–25, agricultural classes 12–22. Net change is gain minus loss, null where no cell has both observations. Counts are 1 km cell classes, not polygon-based municipal areas. The builder checks all existing urban-growth values before writing new layers.

## Optional NVE flood extent

`nve_environment.json` contains a source inventory (request URLs, SHA-256, byte counts, retrieval timestamps), map simplification tolerance (km), and one group `flood200` with source and displayed record counts, the southeast pilot bounds (WGS84 degrees), and simplified closed polygon rings in map kilometres. Only current/updated modelled 200-year inundation polygons fully inside the pilot bounds are shown. Permanent water and low-point classes are excluded. No inference about unshown areas, live warnings, or property-level risk is made. Source: NVE, NLOD 1.0.

## Norwegian commuting

`commuting.json`: one 2024 Q4 SSB 03321 snapshot for 357 Norwegian municipalities. `flows` contains `[home municipality ID, workplace municipality ID, employed people]` for directed, intermunicipal pairs with at least 25 people; `audit` counts the full requested Cartesian matrix (published, within municipality, below threshold, missing). `source.files` stores request identity and SHA-256. The municipality panel lists up to eight partners in each direction. Map lines connect municipal centres; they are schematic, not transport routes, trips or travel-mode statistics. No cross-border commuting or unshown totals are inferred.
## Scandinavian shelter overview

The shelter overview data module contains separate source figures. DK: the official 19 June 2024 municipal inventory (FOU 2023–24, annex 205), all 98 municipality codes, four capacity categories and the published total. Each row and national column reconciles to the published totals. SE: MCF national guidance and official location map; Swedish municipal totals may be added from its downloadable register. The DSB point layer and Norway-only lens remain unchanged. The national definitions are different; no cross-country ranking or coverage ratio is computed.

## `transport.json`

Schema 1, period 2024. Selected Statistics Denmark tables FLYV33, FLYV34, SKIB31 and SKIB32. Each flow names its source table, endpoints, value, unit, category and direction. Values are published in rounded thousands and multiplied by 1,000. Ferry totals combine directions; aviation is directed. Zero/suppressed cells and same-airport observations are not displayed. Airport-to-country observations have no foreign airport or map coordinates. Læsø uses its labelled municipality centre; Fanø's port position is withheld pending verification. Map lines join endpoints, not actual routes. `audit` reconciles the requested matrices; `files` identifies the exact eight requests and hashes. Source/release checks compare the shipped packet with the cached source processor. Table metadata includes `publisher`, `period`, `unit_scale` and `direction` (`directed`, `combined`, or `unspecified`). A false `directed` flag alone does not establish combined directions. A flow-level `period` may override the table period. `freight` is mode-neutral; `rail` is reserved for passenger observations. Statistical region nodes use `kind: "region"`, a source-geography identifier in the node key, and an optional `state` containing an exact verified NordicCiv region FIPS match. They must not use a municipality as a substitute or draw a line from a centroid. The region panel lists exact state matches; unmatched regional endpoints remain named text when connected to a matched endpoint. Source-specific acquisition and validation must be extended before shipping new observations; the existing Danish source checker remains strict.

## Cross-border commuting

`cross_border.json` contains two selected 2023 regional counts from Nordic Statistics COMP53 (Örestat), attributed to the table with the recovered response and metadata SHA-256 values. DK reports residents of Denmark working in Skåne (1,391); SE reports residents of Sweden working in eastern Denmark (20,038). These are not municipality pairs. The owner approved publication of these two attributed observations; no blanket licence is asserted. The original recovery packets are retained locally. Discover uses Copenhagen and Malmö as places to explore the region, not as endpoints of measured routes.

The two selected COMP53 source cells are retained in `tests/fixtures/comp53_2023.json`; unit tests verify the exact response hash and values. This is not a copy of the full table.

### M4 additional source selections (2024)

The same transport packet adds 12 Trafikanalys aviation observations (tables 3.1 and 3.3), 36 SSB 13300 railway cells, and ten selected SKIB32 passenger/freight cells. Unspecified aviation directions remain unspecified; regional rail records include explicit published zeros and within-region journeys. `region.members` is the official 2024 county correspondence, used for navigation only. `port_group.cities` identifies the ports of a multi-port service, not inferred individual pair volumes. Ports absent from the infrastructure inventory have no coordinates. `files` and the Danish audit remain unchanged; `source_receipts` pins additional originals. `python -m pipeline.sources.transport_expansion` retrieves the exact six additional source files into `data/raw/m4-transport`; source/release validation verifies hashes and raw API cells. Built validation reconstructs all supplemental observations from the pinned prepared source rows and checks the unchanged Danish selection separately. Avinor is not included pending reuse permission.

### P6 maritime and cross-border employment

The transport packet contains 123 observations, including 23 additional SKIB31 cells from 12 domestic services (2024, combined directions, published in thousands; one ambiguous zero omitted) and two annual directed Sandefjord–Swedish North Sea port-area passenger movement counts derived from four quarters each in SSB 04225. All 96 selected quarterly cells are retained in the P6 manifest; 88 are reported zeros. No exact Swedish port is inferred. Island endpoints retain their source scope; missing coordinates do not generate map lines. The separate cross_border.json estimated_se_no object contains the 48 estimates in SSB Figure 1 (2023 Q4), grouped by Swedish residence and Norwegian workplace. These are wage earners aged 15–74, not trips; historical groupings, including Viken, remain unchanged. Only source groups with matching county labels are linked for context. The two COMP53 observations remain separate. P6 source receipts and raw-value checks are in pipeline.sources.transport_p6; the original HTML may change, so retain the pinned acquisition artifact for reproducibility.


## Optional population spatial remainder (schema 1)

Legacy world files omit `population_spatial`; their existing interpretation is unchanged. A migrated world has `population_spatial {schema:1, weight_year:2021, source:"census_population_2021", method, records, municipal_allocations, historical_missing_municipalities}`. The source must exist in sources.json with actual source receipt and attribution. `records[] {id,year,hex,population,weight,reason}`: id is a municipality, year 2016 or 2026, hex is the original containing hex or null, population is a nonnegative integer estimate. Reasons: unowned_hex, different_dominant_country, outside_frame, no_spatial_weights. Null hex never receives a fabricated coordinate. Each municipality/year/hex tuple occurs once. `municipal_allocations[] {id, years:{"2016": null or allocation,"2026": allocation}}`; allocation = {published,allocated_on_owned_hexes,spatial_remainder}. All municipal totals and country aggregates must reconcile exactly; unknown 2016 municipal totals remain null. `pop` and `pop_2016` contain only owned-hex estimates; add the remainder once for whole-area totals. No ownership or terrain changes. The density overlay outlines the original hexes independently of the density colour scale; a municipality's published total already includes its remainder. The presence of schema support is not a claim that a census dataset has been released.


`python -m pipeline build population` is an explicit guarded fixed-frame refresh: it consumes the verified official interim census, verified cached municipal polygons and accessibility observation tiles, regenerates population arrays/ledger, density and access lenses, and reconciles grid-peak anchors only within their existing selectable hex. It does not change ownership, footprints, identifiers, or geography. The normal world/regions/lenses paths fail closed once `population_spatial` exists; a full geography migration requires a coordinated replacement, not a silent fallback. The explicit population command cannot use `--no-guard`. Dataset rights and full release acceptance remain separate from technical build validity.
