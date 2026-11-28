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

Recommendation pending measurement: retain existing static LAEA surface and W04 staging tiles for local infrastructure; consider PMTiles only as an independent optional transport/building vector delivery layer. PMTiles requires a range-capable host, byte-range caching, MVT decoding, inverse Web Mercator and Nordic LAEA placement, seam/fragment handling and separate selection IDs. Do not replace the terrain/shared surface contract.

Browser handoff: compare identical fixed cameras in central Oslo, Aurland coastal/valley terrain and Herning rural/urban areas using the existing renderer and a separate candidate adapter. At 10 km and 2 km zoom, record cold and warm network bytes/requests, decode and projection time, visible vertices, frame times, selection consistency and tile-seam continuity. Verify no water/land-cover changes, and retain fallback outside verified coverage. Check HTTP 206 and Content-Range on actual deployment before any PMTiles adoption. No browser result claimed here.
