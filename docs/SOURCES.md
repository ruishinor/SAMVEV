# Source registry

Generated from `web/data/sources.json` (the same list the Almanac shows). Each source's files, URLs, SHA-256 and retrieval dates are in that file and in `data/raw/<id>/manifest.json`.

| id | Title | Publisher | Licence | Used for | Files |
|---|---|---|---|---|---|
| `gisco_grids` | European 1 km grids: EU-DEM elevation, CORINE Land Cover, Tree Cover Density, GEOSTAT population, DEGURBA, service accessibility, road transport performance | Eurostat GISCO / Copernicus Land Monitoring Service / JRC (tiled by J. Gaffuri, github.com/jgaffuri/tiledgrids) | Mixed dataset-specific terms: GEOSTAT 2006/2011 restrict redistribution and commercial use; 2018 rights require verification; 2021 census grid CC BY 4.0; DEGURBA commercial terms require review; Copernicus attribution applies. See docs/SOURCES.md. | terrain, land cover, elevation, hex population weights, urban classes, accessibility lenses | 926 |
| `natural_earth` | Natural Earth 1:10m cultural and physical vectors | Natural Earth (naturalearthdata.com), via github.com/nvkelso/natural-earth-vector | Public domain | rivers, lakes, glaciers, roads, railroads, ferries, ports, sea labels, shelf/coast | 18 |
| `boundaries` | Municipal and regional boundaries (Norway 2024, Sweden, Denmark) and NUTS 2024 | Kartverket (NO, via github.com/robhop/fylker-og-kommuner); Valmyndigheten (SE, via github.com/okfse/sweden-geojson); Geodatastyrelsen DAGI (DK, via github.com/Neogeografen/dagi); Eurostat GISCO NUTS 2024 (via github.com/eurostat/Nuts2json) | NO: CC BY 4.0 Kartverket; SE and DK: verify exact national-source terms; GISCO/Nuts2json geometry: non-commercial terms, © EuroGeographics for administrative boundaries. Commercial clearance unresolved. | municipality of each hex, NUTS 3 region of each municipality, borders | 10 |
| `euronym` | Euronym place-name labels | Eurostat GISCO (from EuroGeographics EuroRegionalMap and the EC towns table) | EuroGeographics Open Data Licence (Euronym v3 data; © EuroGeographics 2024); preserve applicable source-specific attribution and verify downstream conditions. EUPL 1.2 applies to upstream code, not the data. | town labels | 3 |
| `ourairports` | OurAirports airport database | OurAirports (David Megginson et al.) | Public domain | airport locations | 1 |
| `powerplants` | powerplantmatching: matched European power plant database | PyPSA / powerplantmatching (Gotzens, Hofmann et al.), combining ENTSO-E, OPSD, JRC, GEO, GPD | Data: CC BY 4.0 (aggregated from open sources; see project for per-source terms) | energy resources on the map (installed capacity, not generation) | 1 |
| `ssb` | Statistics Norway (SSB) StatBank: population, area, employment by place of work, household income | Statistisk sentralbyrå (Statistics Norway) | NLOD 2.0 / CC BY 4.0 (Statistics Norway) | municipal population and growth, age structure, land area, jobs by industry (yields), income lens, university size | 10 |
| `scb` | Statistics Sweden (SCB) Statistical Database: population, land area, employment by place of work, income | Statistiska centralbyrån (Statistics Sweden) | CC0 1.0 (Statistics Sweden open data) | municipal population and growth, age structure, land area, jobs by industry (yields), income lens | 4 |
| `dst` | Statistics Denmark (DST) StatBank: population, area, employment by workplace, income | Danmarks Statistik (Statistics Denmark) | CC BY 4.0 (Statistics Denmark terms of use) | municipal population and growth, age structure, area, jobs by industry (yields), NUTS 3 membership, income lens | 6 |
| `eurostat` | Eurostat: regional GDP (NUTS 3), electricity production, airport passengers, port freight | Eurostat (European Commission) | Eurostat reuse policy (CC BY 4.0) | Gold (GDP), national energy mix, airport size, port size | 5 |
| `regional_accounts` | Regional GDP from the national accounts of Norway, Sweden and Denmark, with Eurostat exchange rates and PPPs | SSB (tables 09391, 11713), SCB (TAB3138), DST (NRHP, INDKP101), Eurostat (ert_bil_eur_a, prc_ppp_ind, nama_10r_3gva) | NLOD/CC BY 4.0 (SSB), CC0 (SCB), CC BY 4.0 (DST, Eurostat) | Gold (GDP) by region, GDP per person lens, apportioned municipal GDP estimate | 9 |
| `wikidata` | Wikidata: World Heritage Sites, universities and national parks in Norway, Sweden and Denmark | Wikidata (Wikimedia Foundation and contributors) | CC0 1.0 | wonders, university locations | 5 |
| `sodir` | Norwegian Offshore Directorate FactPages and FactMaps: oil and gas fields and production | Sokkeldirektoratet (Norwegian Offshore Directorate) | NLOD 2.0 (Norwegian Licence for Open Government Data) | oil and gas resources, petroleum production | 3 |
| `sgu` | SGU Mineral resources database (mines, quarries and deposits) | Sveriges geologiska undersökning (Geological Survey of Sweden) | CC0 1.0 (SGU open data) | mines and mineral deposits | 2 |
| `links` | Fixed links (Wikidata) and main-port freight (Eurostat) | Wikidata contributors; Eurostat | CC0 1.0 (Wikidata); CC BY 4.0 (Eurostat) | engineering wonders, port size | 2 |
| `camera_uplinks` | Public camera uplinks (links to providers' public webcam pages) | CamStreamer (public camera map), Panomax (public camera search), WebcamCollections (public webcam map), SkylineWebcams and operators' own pages (links only), Wikidata (place coordinates); selection by Samvev | Facts and links only (names, positions, page addresses as published, with attribution); Wikidata CC0. No camera images or streams are copied. | Camera uplinks layer, municipality panel, Discover | 7 |
| `dsb_shelters` | Tilfluktsrom – Offentlige (public shelters) | Direktoratet for samfunnssikkerhet og beredskap (DSB); WFS hosted by Kartverket (Geonorge) | NLOD 1.0 (Norwegian Licence for Open Government Data) | public shelters layer, municipal shelter summary, Council: civil preparedness notes | 4 |

### Added in v0.2
- `ssb/07459_pop_county2024.json` — SSB 07459 on the 2024 counties (county population series).
- `ssb/klass131_changes_2008_2026.json` — SSB KLASS classification 131 (municipalities), code changes 2008–2026.
- `regional_accounts/ssb_11713_gva_industry.json` — SSB 11713, value added by industry and county, 2023.
- `regional_accounts/nama_10r_3gva.json` — Eurostat nama_10r_3gva, value added by industry, NUTS 3, 2021–2023.
- Derived images `web/data/relief/*` (from CORINE Land Cover 2018, EU-DEM, Copernicus Tree Cover Density, Natural Earth
  bathymetry, Kartverket and DAGI boundaries): produced by `pipeline/build/relief.py`; attribution as for their sources.
- Development-only (not distributed): axe-core (MPL-2.0) for the accessibility journey, Playwright (Apache-2.0).

Attribution: contains data from Statistics Norway, Statistics Sweden, Statistics Denmark, Eurostat (© European Union), Copernicus Land Monitoring Service (EEA), © EuroGeographics for the administrative boundaries, Kartverket, the Norwegian Offshore Directorate, the Geological Survey of Sweden, Natural Earth, OurAirports, Wikidata and powerplantmatching (PyPSA).

The [terrain source page](../web/terrain/sources.html) lists the sources and coverage for each close view. The extract records give the Kartverket N50 archive names, checksums, licences and layer coverage for [Bergen](../data/prepared/bergen/source-manifest.json), [Eidfjord](../data/prepared/eidfjord/source-manifest.json) and [Ålesund](../data/prepared/alesund/source-manifest.json).

### Added in v0.4
- `dsb_shelters/tilfluktsrom_4258.gml` — WFS GetFeature `app:Tilfluktsrom`, EPSG:4258, all 555 features (SHA-256 `97ea06cc…`),
  with `capabilities.xml`, `describe_feature_type.xsd` and `hits.xml` (numberMatched). Retrieved 2026-11-27 through the
  browser relay (same URLs, fetched same-origin from wfs.geonorge.no because the build sandbox refuses the host).
  Attribution: "Contains data under the Norwegian licence for Open Government data (NLOD) made available by DSB."
- Reference only (not redistributed): DSB guidance <https://www.dsb.no/sikkerhverdag/egenberedskap/verdt-a-vite-om-tilfluktsrom/>,
  DSB's official shelter map, data.norge.no dataset page, product specification (Geonorge objektkatalog).
- Investigated, not used: Sweden (Myndigheten för civilt försvar skyddsrumskarta — no openly licensed dataset found),
  Denmark (no published national dataset), Beredskap101's static snapshot (superseded by the official register; see METHODOLOGY).


### Added in v0.5
- `camera_uplinks/camstreamer_{NO,SE,DK}.json` — CamStreamer's public map listing per country
  (`/live/update-search-map?country[0]=…`, the request the map page itself makes); `panomax_search.json` — Panomax's
  public camera search; `webcamcollections_map.html` — WebcamCollections' public map page (its embedded map pins);
  `wikidata_webcams.json` — Wikidata items with *webcam page URL* (P4238) in NO/SE/DK; `wikidata_places.json` —
  coordinates of the 21 places shown by pages without coordinates. Retrieved 2026-11-27 through the browser relay
  (same URLs, each fetched same-origin from the provider's own site because the build sandbox refuses those hosts).
- Tracked in the repository: `pipeline/catalogue/camera_uplinks.json` (the reviewed selection, exclusions with reasons,
  categories, provider notes) and `pipeline/catalogue/camera_uplinks_verification.json` (page checks).
- Attribution (in the data, the card and the Almanac): camera names, positions and pages as published by CamStreamer
  and the camera owners, Panomax, WebcamCollections, SkylineWebcams and the operators named on each camera; place
  coordinates from Wikidata (CC0). Pictures belong to their publishers and are not reproduced.
- Terms: none of the providers' pages publishes terms that restrict linking to its public camera pages; Samvev only
  links (no framing, embedding, hot-linking or copying of images or streams) and uses a reviewed subset of each
  listing, never a provider's catalogue as a whole. WebcamCollections publishes no terms of use; Panomax and CamStreamer
  pages are their public galleries.
- Reference only (nothing used): OSIRIS <https://github.com/simplifaisoul/osiris> (MIT; see METHODOLOGY "Camera uplinks").

### Dataset-specific rights reconciliation (2026-11-30)

The source registry is not a commercial clearance certificate. The exact publisher conditions take precedence over generic reuse summaries.

| Input | Verified terms and actual use | Required next step |
|---|---|---|
| Nuts2json 2024, EPSG:3035, 03M | [Upstream data terms](https://github.com/eurostat/Nuts2json#copyright) refer to [GISCO statistical units](https://ec.europa.eu/eurostat/web/gisco/geodata/statistical-units) and [administrative units](https://ec.europa.eu/eurostat/web/gisco/geodata/administrative-units), which restrict commercial use. Four files acquired; country polygons feed world.py frame vertices and coastal assignment buffer. National municipal polygons and statistical classifications independently feed admin.py. The other three Nuts2json filenames have no direct reader identified in default-branch code search. | Evaluate replacing the country footprint with nationally licensed geometry or Natural Earth; preserve frame identity or regenerate every dependent coordinate asset in a controlled candidate. Confirm no other consumers before deleting acquisitions. |
| GEOSTAT population2 via tiledgrids | [Publisher population terms](https://ec.europa.eu/eurostat/web/gisco/geodata/population-distribution) restrict 2006/2011 commercial use and external redistribution, with additional national conditions. The 2021 census grid is CC BY 4.0; the exact 2018 source conditions are not established. geo.py ingests 2006/2011/2018/2021; world.py explicitly uses 2018 weights to allocate national-agency municipal totals to hexes and feeds weighted lenses. Historical hex values are estimates, not historical GEOSTAT cell exports. | Urgently establish the exact 2018 input and downstream permissions; check tracked and published outputs for 2006/2011 records before further redistribution. Stage a 2021-only weight candidate using verified input lineage and compare hex assignments, population totals and lenses. Do not label existing derived outputs commercially cleared. |
| DEGURBA, accessibility and road transport performance | Bundled into gisco_grids; DEGURBA publisher requires attribution and commercial terms review. Exact accessibility/transport product versions and conditions need checking. | Trace each info.json and original dataset, verify rights separately, isolate or replace affected lenses as appropriate. |
| Euronym v3 UTF/50 | [Upstream README](https://github.com/eurostat/euronym#copyright) identifies the [EuroGeographics Open Data Licence](https://www.mapsforeurope.org/licence) and © EuroGeographics 2024. That licence permits commercial exploitation subject to its conditions. regions.py uses the labels to choose settlement anchors and cities.json contains selected names/coordinates. | Preserve required attribution; verify applicable downstream notices and version-specific conditions. No blanket non-commercial classification. |
| OSM and Overture ODbL | See terrain source documentation and separate OSM/Overture databases. | Check visible attribution at every relevant map layer and access to the corresponding derivative database; keep source-specific terms separate from MIT. |

This review updates licence descriptions only; existing numerical and geographic outputs are unchanged. No rights clearance, source replacement, or finding of actual unlawful redistribution is asserted. The public educational application is not certified for commercial reuse. Avoid expanding distribution of unresolved inputs pending review.


### Official census population replacement (opt-in intake)

The official Eurostat Census 2021 V3 archive (European Commission – Eurostat/GISCO, CC BY 4.0) is separately registered as `census_population_2021`. Explicit `python -m pipeline fetch census_population_2021` and `python -m pipeline process census_population_2021 --strict` retrieve and process the pinned archive; ordinary fetch/process/all do not implicitly download it. Processing verifies the original archive and publisher metadata, preserves ETRS89-LAEA lower-left metre coordinates, confidential and unavailable codes, all reporting-country tags and separate unallocated rows. The normalized interim NPZ is a candidate source, not a published map. The catalogue records it only once the world uses the corresponding source identifier. No change to existing terrain inputs or map origin is implied.
