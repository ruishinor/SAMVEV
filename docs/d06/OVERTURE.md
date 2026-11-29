# Buildings in Oslo–Lillestrøm, Aurland and Herning

The WebGL close view uses Overture Maps Foundation release `2026-11-18.0` from R02 revision
`159d5a1028b97f2bbae6badd5525ebe6057206f2`. Aurland includes 2,800 footprint parts in a
15.36 × 15.36 km pilot, with a close-up preset for Aurlandsvangen. Oslo–Lillestrøm includes
192,309 footprint parts in a 30.72 × 23.04 km pilot. Part counts are before tile clipping.
Coverage varies by location. The source records show the published outline geometry. Surveyed
ground perimeters, completeness and building heights have not been verified.

At map widths up to 2.1 km, Aurland displays the R02 footprints automatically. Oslo–Lillestrøm
uses N50 by default. The Terrain pilot checkbox enables Overture up to 2.1 km across
Oslo–Lillestrøm and up to 10 km around Lillestrøm. The wider view uses the 16 tiles in the
15.36 × 15.36 km Lillestrøm area and draws larger outlines first as the map zooms out.
Only drawn outlines replace overlapping N50 buildings.
N50 fills gaps and stays available when an outline tile fails.

Kartverket N50 has building points, generalized areas and roof-edge lines. The map draws the
areas and, closer in, the points. Roof edges remain available in the data. Herning uses mapped
OpenStreetMap outlines from its own snapshot and database. The original illustrative settlement
symbols still appear where there is no overlapping drawn building. The overlay follows the
existing terrain surface. Steep slopes can distort outlines, and hills do not occlude this
Canvas layer. The footprint fill has higher contrast in built-up areas and on green slopes.

N50 is attributed to Kartverket (CC BY 4.0). Herning keeps its OpenStreetMap attribution and
ODbL 1.0 database. Overture has its own OpenStreetMap and Overture Maps Foundation attribution
and ODbL 1.0 database. The terrain sources page links to the tile indexes and source records.

## Static tiles and measured transfer

Each provider has a separate index and reuses D07's underlying terrain tile loader. D06 requests
building tiles while D07 requests transport tiles. The Norwegian and Danish building-only
compiles keep every selected source record, including its ID, coordinates, fragment number and
attributes. The Oslo Overture runtime tiles keep the IDs and all polygon vertices, with coordinates
rounded to 1 mm where the polygon remains valid and distinct vertices stay distinct. Tile-edge
coordinates and polygons that fail those checks keep the original precision. Full source attributes
are available in R02. Aurland uses the original tiles.

Run `python tools/d06_buildings.py --check` from a full checkout to compare the compiled outputs
with the pinned inputs. The runtime indexes record the original index and tile hashes. The source
datasets remain in W04 and the pinned R02 revision. The compiler uses the original runtime copies
in the pinned D06 draft, which also supplies the map projection metadata.

| Runtime tiles | Tiles | Original compressed bytes | Compiled compressed bytes |
| --- | ---: | ---: | ---: |
| Oslo–Lillestrøm N50 | 48 | 5,556,306 | 1,848,674 |
| Oslo–Lillestrøm Overture | 48 | 38,495,724 | 21,704,397 |
| Aurland Overture | 16 | 477,635 | 477,635 |
| Herning OSM | 16 | 6,161,881 | 4,538,041 |

Browser measurements used cold 1440 × 900 Chromium views at 2 km. Figures are compressed tile
response bodies, excluding headers, tile indexes and other layers. Each row used four tile
requests except Aurlandsvangen, which used one. Cache bytes are the loader's estimate.

| View and provider | Tilt | Bytes before | Bytes after | Retained parts / vertices | Estimated cache bytes after |
| --- | ---: | ---: | ---: | ---: | ---: |
| Oslo N50 | 30° | 1,093,578 | 576,778 | 4,405 / 31,609 | 4,353,781 |
| Oslo Overture | 30° | 8,892,208 | 4,956,381 | 41,095 / 392,567 | 37,625,849 |
| Lillestrøm N50 | 30° | 549,899 | 171,686 | 1,473 / 9,889 | 1,425,238 |
| Lillestrøm Overture | 30° | 5,157,994 | 2,885,980 | 26,091 / 221,851 | 22,734,651 |
| Aurlandsvangen Overture | 0° | 194,079 | 194,079 | 1,067 / 8,352 | 1,331,231 |
| Aurland mountains Overture | 45° | 272,836 | 272,836 | 1,561 / 11,543 | 1,904,358 |
| Herning OSM | 30° | 3,488,992 | 2,513,819 | 15,685 / 150,106 | 15,725,782 |

The Oslo option retains N50 as a fallback, so its cold view requests both providers. Steep camera
angles can request more N50 tiles. Overture retains at most four tiles per area at 2.1 km and at
most 16 in the wider Lillestrøm view. It loads one tile at a time. The 16 Lillestrøm tiles total
7,036,341 compressed bytes. Low-end device and slow-network interaction timings were not measured.

Browser journey 77 checks Overture in Aurlandsvangen, original footprint IDs in Oslo and Lillestrøm,
attribution, failed-tile recovery, municipality clicks and zoom fallback. The 10 km Lillestrøm check
also picks an NVDB bridge over the Nitelva river. The existing Herning and D07 journeys cover
their own source and interaction checks.

## Lillestrøm interaction

The 10 km view keeps the 16 pilot tiles warm during a drag. It releases the extra tiles on leaving
that view. The first drag profile showed repeated tile decoding and expensive Canvas composition.
Batching the fills, skipping smaller shapes at 10 km and keeping the pilot tiles warm reduced the
95th-percentile frame interval from 283.4 ms on the first candidate to 16.8 ms.

Each row is one matched 10-second drag at 1440 × 900 and 24° tilt in Chromium with SwiftShader.
The baseline was main at `4ddb1925d8e3aa5e1af707c72410565813f5ce3f`. Overture was enabled in
both runs. The baseline supports Overture at 2 km. Values are milliseconds.

| Map width | Main p95 / slowest frame | Pilot p95 / slowest frame | Main / pilot median warm redraw |
| --- | ---: | ---: | ---: |
| 10 km | 16.8 / 266.7 | 16.8 / 233.4 | 60.6 / 67.4 |
| 2 km | 16.8 / 183.4 | 16.8 / 100.1 | 69.4 / 51.2 |

Run `python tests/terrain_review.py BASE_URL OUT_DIR --surface --case lillestrom --profile --overture`
to repeat the comparison. Hardware-accelerated desktop and physical phone runs are still needed
before changing the default renderer.
