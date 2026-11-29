# D06 — Herning building pilot

The Norwegian pilot merged in PR #26. This independent candidate reuses the validated Herning OSM LAEA tiles from 5aa06cb38533efe6a274b46d449d092a66bba01f. No new download or change to the terrain, water, road, or statistical pipeline.

The source snapshot is 28 November 2026. There are 27,649 building geometry parts before tile clipping, across a 15.36 km square. The original 16 mixed infrastructure tiles are preserved byte-for-byte and the runtime retains only building outlines. This is a separate Open Database License 1.0 database with source GeoJSON, provenance, validation and tile checksums under web/terrain/buildings/osm/herning. The runtime map links to OpenStreetMap attribution whenever these tiles are active. N50 retains its own directory, licence and cache budget.

Herning loads at widths up to 3 km, with a two-request limit, separate 64 MiB cache-accounting budget, 2 MiB compressed and 16 MiB decompressed per-tile limits. These are independent of N50's limits. The same terrain placement and overlap-only fallback rules apply. OSM building outlines are not surveyed heights or complete coverage; no height or architectural details are added.

Acceptance remains pending until actual decoder validation and matched 2 km browser observations succeed. The mixed payload is 6,161,881 bytes across 16 tiles; a building-only compile may reduce transfer costs. The existing 2D overlay is not a depth-occluded building mesh. The database is distributed separately under ODbL; the rest of NordicCiv retains its existing licences.
