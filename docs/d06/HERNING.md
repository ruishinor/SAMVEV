# D06 — Herning building pilot

The Herning pilot merged in PR #32. It uses validated Herning OSM LAEA tiles from
`5aa06cb38533efe6a274b46d449d092a66bba01f`.

The source snapshot is 28 November 2026. There are 27,649 building geometry parts before tile
clipping, across a 15.36 km square. The building-only compile keeps the original outlines, IDs
and source checksums. The separate Open Database License 1.0 database has source GeoJSON,
provenance, validation and tile checksums under `web/terrain/buildings/osm/herning`. The map
links to OpenStreetMap attribution while these tiles are active.

Herning loads at widths up to 3 km, with a two-request limit, separate 64 MiB cache-accounting budget, 2 MiB compressed and 16 MiB decompressed per-tile limits. These are independent of N50's limits. The same terrain placement and overlap-only fallback rules apply. OSM building outlines are not surveyed heights or complete coverage; no height or architectural details are added.

The 16 original mixed tiles total 6,161,881 compressed bytes. The 16 building-only tiles total
4,538,041 bytes. See [measured transfer and verification](OVERTURE.md#static-tiles-and-measured-transfer).
