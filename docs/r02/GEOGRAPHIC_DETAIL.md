# R02 — Geographic detail and tile delivery

Staging only, based on W04; do not merge this branch to main. Reuse the W02 source assets and W04 tiles without downloads or re-compilation. W04 already contains roads, paths, rail, generalized building polygons/points, roof edges, quays and piers. W02 includes Aurland and Oslo–Lillestrøm industrial and settlement areas. W04 cannot identify specific bridges solely from medium L or surveyed building footprints from N50. No W03 branch was discoverable at inspection; do not alter Herning water or infer dry land.

## Independent work

- Herning: official GeoDanmark data is open, but the current WFS requires an API key or OAuth (https://datafordeler.dk/dataoversigt/geodanmark-vektor/geodanmark-vektor-wfs-entiteter/). This branch does not have verified credentials. Use a single bounded OSM query for missing infrastructure only; record exact query, snapshot, response hash and filtered source. Do not use OSM as a water or land-cover replacement. OSM selection is not complete authoritative coverage. No nationwide download.
- Norway: NVDB road objects are NLOD (https://dataut.vegvesen.no/dataset/nasjonal-vegdatabank). Explicit bridge and tunnel records remain a separate official bounded acquisition task. No claim that W02/W04 coverage is complete; no FKB or other restricted footprints acquired.
- Compare W04 exact fragments with two Tippecanoe MVT pyramids, zooms 12–16, packaged as PMTiles. Keep source IDs and fragment IDs, source classes and serialized native attributes. Disable feature and size limits and tiny polygon reduction in both variants; compare default line simplification against disabled line simplification. Quantization and clipping still apply. Report decoded fragment survival, vertices, bytes per zoom and one local range-read sample; do not equate those with browser performance. W04 single LAEA grid versus five Web Mercator levels is not an equivalent zoom pyramid; compare per-level as well as archive totals.

## Run

From repository root with Python dependencies numpy, rasterio, pyproj, Shapely 2, osmium, pmtiles and mapbox-vector-tile, and Tippecanoe on PATH:

    python tools/r02_geographic_detail.py osm
    python tools/r02_geographic_detail.py osm --offline
    python tools/r02_geographic_detail.py benchmark

The first command makes one bounded request. The offline command requires the retained hash-checked XML and manifest. The benchmark uses the existing W04 index and tiles. No runtime modifications. Read the generated reports before interpreting results; absence of a report is not success.

OSM artifacts under data/prepared/r02/osm are ODbL 1.0, © OpenStreetMap contributors, https://www.openstreetmap.org/copyright and https://opendatacommons.org/licenses/odbl/1-0/. Keep the derivative database available under ODbL when distributing it; retain separate storage and attribution from N50. W04-derived benchmark artifacts are Kartverket N50 Kartdata CC BY 4.0, clipped, transformed, quantized and tiled. Existing source dates and licenses are in W02/W04 manifests.

## Class mapping and integration

OSM highway values are retained as road-or-path; railway active-mode tags as rail; building polygons as building-area; residential/commercial/industrial as separate area roles; pier/quay/bridge as explicitly tagged lines or area=yes polygons; crossing nodes as crossing-point. Preserve bridge/tunnel/layer tags independently; no heights, connectivity or road width inferred. Preserve exact pilot LAEA clipping and WGS84 storage. Source IDs identify OSM elements, part suffixes identify snapshot-specific clipping fragments. No automatic reconciliation with national sources; keep OSM separate and use only after coverage/overlap review.

Recommendation following measured results: retain existing static LAEA surface and W04 staging tiles for local infrastructure; consider PMTiles only as an independent optional transport/building vector delivery layer. PMTiles requires a range-capable host, byte-range caching, MVT decoding, inverse Web Mercator and Nordic LAEA placement, seam/fragment handling and separate selection IDs. Do not replace the terrain/shared surface contract.

Browser handoff: compare identical fixed cameras in central Oslo, Aurland coastal/valley terrain and Herning rural/urban areas using the existing renderer and a separate candidate adapter. At 10 km and 2 km zoom, record cold and warm network bytes/requests, decode and projection time, visible vertices, frame times, selection consistency and tile-seam continuity. Verify no water/land-cover changes, and retain fallback outside verified coverage. Check HTTP 206 and Content-Range on actual deployment before any PMTiles adoption. No browser result claimed here.

## Verified acquisition and packaging checkpoint

The first R02 execution committed the source and benchmark files, not merely a workflow. Herning: 40,693 geometry parts, including 27,649 building polygons, 12,258 roads/paths, 114 rail, 494 crossings, 34 bridge parts, 44 piers, and 100 settlement/industrial/commercial areas. Compressed GeoJSON 3,226,407 bytes; SHA-256 e08a0760477c3021cf643d7a046ca90f0fe0530b4912514ef57b494bdb390c1e; zero repaired or rejected features reported. Retained source and manifest are in data/prepared/r02/osm/herning/.

Measured W04 baseline: 48 LAEA tiles, 5,556,306 payload bytes plus 198,830 index bytes. Tippecanoe 2.79.0: normal archive 14,093,767 bytes; no-line-simplification archive 14,511,122 bytes. Both preserve 45,937 of 45,945 input fragments at z16; missing eight fragments are not accepted as lossless. At z12, normal simplification reduces vertex count from 317,072 to 243,819. At z16 the payload totals are 5,495,739 and 5,520,072 bytes before archive directory overhead. Single-level LAEA versus multilevel MVT is not a like-for-like archive comparison. No browser performance result. Retain current LAEA format; no production PMTiles dependency.

## Follow-on staging

The existing Herning source is reused without reacquisition. New Norwegian OSM requests select building ways and multipolygon relations only, in the established Aurland and Oslo–Lillestrøm bounds. FKB is restricted (https://transportportal.no/nb/datasets/856e4466-bd65-3f09-adfd-18596e2d3a58/fkb-bygning); the building2osm project reports its INSPIRE WFS no longer delivers polygons (https://github.com/NKAmapper/building2osm). The OSM alternative is a separate mapped footprint layer, not authoritative survey geometry. Do not merge it into N50 or infer heights. Compile each pilot with tools/r02_laea_tiles.py using W04 tile indices and clipping rules; retain IDs, per-feature measures, source tags, bounds, per-tile hashes and readback checks. Check committed index.json for actual results, not the presence of this note. No runtime changes.

## Herning LAEA delivery confirmed

The generated index and all 16 tile files are committed in data/prepared/r02/laea/osm/herning/. Snapshot 2026-11-28T23:05:49Z. Input 40,693 source parts; output 41,613 tile fragments, 6,161,881 compressed bytes, largest tile 1,386,531 bytes (0-119-480; 9,269 fragments), median tile 329,361 bytes, four tiles exceed 500,000 bytes. All source IDs and class counts preserved, geometry and clipping measures checked by the compiler. This is a staging payload, not a measured browser transfer or frame time. Keep LAEA; prioritize a bounded visible-feature/loading budget before enabling dense building layers. Do not automatically suppress legacy data from tile presence.

## Independent additional sources

Norwegian OSM footprint output files remain absent at inspection; the specific failed request or workflow step was not accessible via the connector. Do not blindly retry Overpass. Fallback: Overture buildings release 2026-11-18.0, ODbL, bounded to the original two Norwegian pilots, with source IDs and per-feature provenance. Skip a pilot if its OSM footprint validation report already exists. Overture is conflated mapped/ML-derived geometry, not surveyed FKB. Official NVDB API Les v4 bridge (60) and tunnel (581) queries are separate NLOD data. Retain geometry metadata; a centerline is not a bridge deck or tunnel volume. Both tasks are independently implemented in tools/r02_additional_sources.py and .github/workflows/r02-additional-sources.yml. No verified new output is implied by these files. Direct DNS resolution failed for NVDB, Overpass and Overture in the execution container. Use the actual source manifests and validation files on this branch when available; leave main and the renderer unchanged.

## Norwegian footprint acquisition confirmed

Overture release 2026-11-18.0 successfully acquired and processed both existing Norwegian pilots. Aurland: 2,800 polygon parts, 306,036 compressed bytes, SHA-256 035c8377d492c97fb721573d8a748a7ecaa4566ca956465270001a93898c38df. Oslo–Lillestrøm: 192,309 polygon parts, 23,880,182 compressed bytes, SHA-256 795b67e7e0d42fccd9ce52e6d3c5d88a92dd5c3bdd1f4df8048fcd7014d51d1a. Both reports record zero repairs or missing input geometry; bounding-box objects outside exact pilot are excluded. Source records and provider attribution are retained independently under ODbL. Do not reacquire these inputs. The LAEA compiler now accepts --provider overture; run the existing offline workflow for both pilots. No Norwegian OSM footprint output or official NVDB output was present at inspection. No production PMTiles or renderer change.
