# D08 mapped economic areas — bounded offline preparation

Uses existing W02 N50 land-cover polygons and the exact R02 Herning OSM source snapshot at 815bf887fa1a6b68b3d563024f74b5f804a8e491. No network source requests, inferred site layouts, new coordinates or changes to existing economic observations. Source inventories: Oslo–Lillestrøm 66 industrial, 12 quarry, 3 airport and 1 runway geometry parts; Aurland 2 quarry parts; Herning 27 industrial and 7 commercial parts. These are 118 mapped source parts, not facility counts. N50 CC BY 4.0 and Herning ODbL remain separate in the per-region manifests and original derived source database.

Reuse the W06 validated boundary compiler with an explicit input function and output path. Preserve original source IDs, source classes, relevant dates and available ICAO/IATA identifiers. Do not infer a named facility from proximity. Source polygon boundaries are clipped before tile splitting, with pilot-edge removal and D04 water exclusion in Norway; Herning remains subject to the existing effective-land/WorldCover guard at runtime. Boundary length, tile hash, readback geometry and source counts are checked. No material replacement, port assignment, facility capacity or operating assumptions. D07 quays and piers already provide mapped harbour detail.

Run the branch-only preparation workflow. When it passes, copy the validated assets into a runtime candidate on the merged D05 baseline, using the same bounded landscape-layer architecture and a separate attribution for OSM. Do not merge the preparation workflow to main. Further actual named-site/park extents require source identity validation.

## Runtime candidate

Preparation run 46210544819 passed; 80 tiles, 169,287 bytes. Exact output blobs reused at web/terrain/economic-areas. Existing landscape decoder, viewport, water-cell guard and bounded drawing reused through source-specific configuration; no new engine. Source-specific styles and attribution, lens fallback; no named-facility association or statistical changes. Mandatory journey 81. Dependent on D05 #37; reconcile against its merged revision before publication.
