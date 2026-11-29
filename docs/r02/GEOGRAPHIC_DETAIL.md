# R02 — Additional geographic detail and tile delivery

Verified staging snapshot: 5aa06cb38533efe6a274b46d449d092a66bba01f on staging/r02-geographic-detail. Integration retains the existing Nordic LAEA grid and W02/W04 infrastructure. No runtime renderer, terrain, water or land-cover changes. Raw source observations remain separate; the assets are not a complete infrastructure inventory.

## Delivered data

| Pilot | Provider | Feature parts | LAEA tiles | Compressed tile bytes |
|---|---|---:|---:|---:|
| Herning | OSM, snapshot 2026-11-28T23:05:49Z | 40,693 | 16 | 6,161,881 |
| Aurland | Overture Buildings 2026-11-18.0 | 2,800 | 16 | 477,635 |
| Oslo–Lillestrøm | Overture Buildings 2026-11-18.0 | 192,309 | 48 | 38,495,724 |
| Aurland | NVDB types 60 and 581 | 42 | 16 | 7,706 |
| Oslo–Lillestrøm | NVDB types 60 and 581 | 1,072 | 48 | 179,972 |

Every listed LAEA compilation passed input checksum, class-count, geographic-alignment, geometry validity, measure-conservation and source-ID readback checks. Aurland NVDB contains 38 bridge and 4 tunnel geometry parts; Oslo–Lillestrøm 1,050 bridge and 22 tunnel geometry parts. NVDB source objects and clipped geometry parts are distinct counts. Native geometry may follow the road centreline; do not infer deck height, tunnel volume or connection topology. No repair or missing geometry was reported in the two Overture or NVDB acquisition reports.

Source-specific validation, acquisition dates, original bounding boxes, retained-source hashes and licence details are in each data/prepared/r02 provider directory. OSM and Overture buildings are separate ODbL datasets; © OpenStreetMap contributors and Overture Maps Foundation as applicable. See https://www.openstreetmap.org/copyright and https://docs.overturemaps.org/attribution/. Retain derivative database availability and attribution. NVDB: Statens vegvesen, NLOD 1.0 per the v4 API OpenAPI licence metadata (https://nvdbapiles.atlas.vegvesen.no/api-docs/vegobjekter). N50: Kartverket, CC BY 4.0. Do not combine source databases or infer authoritative coverage.

The staging snapshot also holds 1,776 Aurland OSM building geometry parts (16 LAEA tiles, 256,818 bytes). Overture is the selected Norwegian footprint layer here, for consistency across the two pilots and its larger Aurland mapped inventory. This is not a completeness or accuracy ranking. Do not draw both footprint inventories by default. No further source acquisition is needed for these pilots; detailed FKB and official GeoDanmark infrastructure remain separate access-limited enhancements.

## Reuse

Use Python 3.12, numpy, rasterio, pyproj and Shapely 2. From repository root:

    python tools/r02_laea_tiles.py herning --provider osm
    python tools/r02_laea_tiles.py aurland --provider overture
    python tools/r02_laea_tiles.py oslo-lillestrom --provider overture
    python tools/r02_laea_tiles.py aurland --provider nvdb
    python tools/r02_laea_tiles.py oslo-lillestrom --provider nvdb

These use the committed processed geographic sources offline. Prefer the existing generated assets. The acquisition utilities and branch-scoped workflows remain available in the staging branch; do not repeat live downloads. Original OSM XML and normalized retained Overture/NVDB source records accompany the outputs. NVDB uses native UTM33 coordinates (SRID 5973, horizontal EPSG:25833), documented start-token pagination, terminal empty-page detection and actual response hashes. Elevation is not used for placement.

## Measured tile-format comparison

The committed benchmark report compares the exact W04 44,101 source parts / 45,945 fragments. W04 LAEA: 48 tiles, 5,556,306 compressed payload bytes + 198,830 index bytes. Tippecanoe 2.79.0 PMTiles: normal 14,093,767 bytes; no-line-simplification 14,511,122 bytes (five Web Mercator levels). Both retained 45,937 of 45,945 input fragments at z16; eight absent. Normal simplification reduced z12 vertices from 317,072 to 243,819. At z16 payload sizes were 5,495,739 and 5,520,072 bytes. Single-level LAEA and five-level MVT storage are not equivalent. Local range reads were measured; no browser-performance improvement was established. Retain LAEA. The two experimental archives and exact hashes remain at https://github.com/ruishinor/nordicciv/tree/5aa06cb38533efe6a274b46d449d092a66bba01f/data/prepared/r02/benchmark/oslo-lillestrom rather than adding 28.6 MB of experimental binaries to main.

## Integration boundary

Load only intersecting tiles at appropriate close zoom; preserve source IDs and source separation, and sample the established shared surface. Do not infer building heights or route connectivity, and do not suppress existing geographic layers simply because a tile exists. Herning's largest tile is 1,386,531 bytes; Oslo–Lillestrøm Overture reaches 3,203,254 bytes. Before runtime integration, use a bounded feature and byte loading budget, cache limits and independent buildings/transport visibility. Compare fixed cameras in urban Oslo, coastal/valley Aurland and rural/urban Herning at 10 km and 2 km; check frame time, cold/warm load, seams, picking, existing water/land-cover authority, and fallback outside source coverage. The staging assets are not loaded by the production renderer yet.

## Validation records

- W02 offline: https://github.com/ruishinor/nordicciv/actions/runs/46197980341
- W04 staging: https://github.com/ruishinor/nordicciv/actions/runs/46198284433
- Overture LAEA: https://github.com/ruishinor/nordicciv/actions/runs/46201836291
- NVDB acquisition: https://github.com/ruishinor/nordicciv/actions/runs/46202334943
- NVDB LAEA: https://github.com/ruishinor/nordicciv/actions/runs/46202488877

The integration candidate copies only verified selected staging blobs and the benchmark report, not unrelated historical files, acquisition workflow definitions or experimental archive binaries.
