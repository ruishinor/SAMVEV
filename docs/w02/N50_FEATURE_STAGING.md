# W02 — N50 geographic staging complete

Starting revision: 2eee055931cefbb5d435f59f46192f6b09648791, verified descendant of f7c3e23cf006a57c64ada67735331673d36de745.
Branch: staging/w02-n50-features. No runtime changes or merge.

## Recovered data

All 15 original municipal FileGDB archives (96,850,418 bytes) matched the original D04 SHA-256 and byte counts. The original archives were not in the earlier processed-water artifacts or mounted worktree, so recovery used the preserved Geonorge FGDB feed and exact filenames. Recovery URLs and hashes are in sources.json. No substituted snapshots or national acquisition.

Acquisition and extraction: [run 46197581635](https://github.com/ruishinor/nordicciv/actions/runs/46197581635). Asset commit: 5a87b71ad4da6da7809c26048d1f619911b69dd3. Artifact 15283514365, 23,746,345 bytes, SHA-256 0fa1c82ac563f9e32f07da96509e260a05cdfa107e3b827f7b9db61cb5521fc2. Git contains the outputs; artifact expiry does not prevent reuse.

| Pilot | Geometry parts | Compressed bytes | Invalid geometries |
| --- | ---: | ---: | ---: |
| Oslo–Lillestrøm | 64,361 | 17,991,376 | 0 |
| Aurland | 4,977 | 5,727,358 | 0 |
| Total | 69,338 | 23,718,734 | 0 |

Eight compressed WGS84 GeoJSON files per pilot, clipped in Nordic LAEA, with native classes, source attributes, archive/layer/FID/split-part identifiers, source dates and licence. Counts are geometry parts, not necessarily unique objects. Source-scoped FIDs are not globally persistent IDs. The inventories also record non-selected FileGDB layers. The 20230401 N50 specification describes a cartographic 1:50,000 product.

## Offline validation

[Run 46197980341](https://github.com/ruishinor/nordicciv/actions/runs/46197980341) passed. Report commit: 918be491374ec6fe521741a4bb7102c3a1abfc67.
See data/prepared/w02/n50/offline-validation.json. All 16 files matched checksums, size, geometry types, identifiers, counts, classes, pilot bounds and validity. One same-archive exact same-class transport geometry duplicate in Oslo–Lillestrøm; retain both source records until attributes and rendering overlap are reconciled. No exact cross-archive duplicates detected by this comparison. Near-duplicates and network topology were not tested.

| 10 m pixel-centre samples | Oslo–Lillestrøm | Aurland |
| --- | ---: | ---: |
| Total | 7,077,888 | 2,359,296 |
| Non-foreshore land polygons | 6,176,703 | 2,071,769 |
| Existing D04 water polygons | 897,981 | 287,527 |
| Exposed freshwater bed | 3,204 | 0 |
| Multiple land polygons | 0 | 0 |
| Land/water overlap | 0 | 0 |
| Outside all three | 0 | 0 |

Full sampled areal coverage with foreshore included does not establish completeness of transport/buildings or positional accuracy. Preserve D04 unknown classification for exposed freshwater bed rather than declaring it dry land. No source or runtime water changes.

## Integration specification

Use existing D03R/D04/D05 surface, projection, grid and layer interfaces. Convert the staged coordinates through the existing Nordic LAEA transformation; tile or index only the layers needed for a future renderer implementation. Do not ship the complete source GeoJSON collections to the browser. Keep WorldCover source observations separate; keep existing elevation, water and fallback outside the pilots. Preserve 10 m source distinctions; 2 km zoom does not increase original source precision.

| Feature | 10 km view | 2 km view | Replacement rule |
| --- | --- | --- | --- |
| Road network | Main road categories and active rail | Additional roads, paths and cycle routes | Use Veglenke typeveg, vegkategori, vegfase; Bane anleggstype and banestatus. Hide ferry routes from road pavement; never infer lanes or routing topology. Replace abstract links only when equivalent coverage is established. |
| Crossings | Selected elevated links | Elevated, underground and enclosed sections | Use medium, not geometric intersections. L is elevated, not necessarily a bridge; U is underground, B enclosed, T ground. No deck height or unique bridge count. |
| Built areas | BymessigBebyggelse, Tettbebyggelse, Industriområde | Bygning polygons or points; Takkant optional | Generalized building polygons and roof edges are not surveyed ground footprints. Avoid double drawing points/polygons/roof edges for the same building; no invented heights. |
| Forest | Skog extent | Native forest boundaries; Tregruppe points where appropriate | Skog includes clearcuts; use WorldCover tree cover as a distinct observation, not a claim of canopy everywhere. Tregruppe can represent a tree or group, not an individual inventory. |
| Agriculture | DyrketMark | Native boundaries | Includes cultivated pasture and short-term fallow; no distinct pasture class in recovered polygon inventory. Do not infer parcels, crop identity or ownership. |
| Wetland | Myr | Native wetland boundaries | Myr covers open marsh/bog vegetation, not every wetland type. Keep FerskvannTørrfall separate. |

Observed transport values: 334 Oslo and 15 Aurland Veglenke parts with medium L, 97 Oslo Bane parts with medium L; 89/11 underground road parts and 44 Oslo underground rail parts; one enclosed Oslo road part. These are link parts, not bridge/tunnel inventories. Road types observed include enkelBilveg, sti, traktorveg, gangOgSykkelveg and passasjerferje. Do not map every Veglenke as a road. Official code lists and class definitions are linked from integration-mapping.json.

## Reuse

Run `python tools/w02_validate.py` to check committed assets offline, or use the offline validation workflow. Do not repeat acquisition. If regeneration is needed in a fresh checkout with no W02 output directory, run `python tools/w02_n50_features.py --archives data/raw/d04-n50-source` with the original files, or add `--recover` only if originals are unavailable. Changed hashes are rejected; the provider feed is not a permanent archive. Python 3.12, Fiona/OpenFileGDB, pyproj, Shapely 2, rasterio, NumPy.

Kartverket, N50 Kartdata, CC BY 4.0; clipped and transformed. No nationwide acquisition, Herning changes, runtime deployment or merge. W02 staging is complete; finer FKB/building/parcel detail, bridge-specific geometry/height, runtime integration and visual/performance tests belong to separate work.
