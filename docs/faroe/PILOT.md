# Faroe Islands pilot — preparation before D10 integration

Status: source acquisition candidate, not runtime coverage. D10 runtime PR #42 and staging PRs #33, #45 and #46 were open at baseline 36ac4c238034fadb7ec5af99498f5b86e1d2057a. Reconcile their eventual merged revisions before adding runtime presets or indexes.

## Bounded scope

WGS84 acquisition envelope west -7.10, south 61.95, east -6.57, north 62.24. This is a selection envelope, not a territorial boundary. Centre Tórshavn, harbour and Nólsoy; road/tunnel corridor Eysturoyartunnilin to Runavík and Strendur. Operator confirms the tunnel connection (https://www.tunnil.fo/english); SSL confirms route 90 Tórshavn–Nólsoy (https://www.ssl.fo/en). Keep ferry route geometry and service claims separate; never derive an edge from nearby ports. Bridge and pier geometry only when explicitly mapped. No routing graph or navigation product.

## Source priority

- Umhvørvisstovan islands (Oyggjar polygons), Bygdir settlement points, Bygningar building polygons and Vegir detailed road lines including road_type 10 Skipaleið, native tunnel and road_status fields: https://www.foroyakort.fo/vevt%C3%A6nastur/
- Faroese DTM FO_DTM_2009_10m (2009 photogrammetry, ArcticDEM gap fill; published 66 MB): https://www.foroyakort.fo/tak-datur-nidur/dtm-og-dsm-haeddarmodell . Validate vertical datum before runtime. Use 30 m aligned raster first, not a new renderer; 10 m source does not imply 10 m displayed mesh.
- Explicit port, quay, bridge and ferry geometry gaps: separate Geofabrik Faroe Islands OSM PBF (https://download.geofabrik.de/europe/faroe-islands.html), ODbL, preserve element types/IDs, route memberships and name tags. Not acquired by first script; no blanket replacement or inferred links. Distinguish bridge attribute from elevated level, proposed/construction from existing, and source geometry from operator-confirmed service.
- Faroese statistics: reuse D10 #35; do not assign Danish municipality codes or infer population, flows or service frequencies from features. Native codes and dates remain distinct.

Terms: https://www.foroyakort.fo/um-foeroyakort/terms-and-conditions-in-english permits redistribution and modification with attribution, dataset names and download dates, link to terms, no endorsement and no nautical navigation. Use required source reference and front-page attribution where applicable; do not label as CC BY without dataset-specific confirmation. Do not distribute address/owner/internal personnel fields. OSM remains a separate ODbL database.

## Delivery

Run `python tools/faroe_acquire.py` on a fresh checkout with numpy, rasterio, pyproj and shapely. The first stage retrieves bounded official vector features with explicit ID inventories and batches, selected attributes and coded domains, response hashes, source names, date, geometry validation and readback. DTM uses capped download and aligned 30 m crop, retaining source/output hashes and NoData. A failed source is recorded independently. Source outputs are not runtime tiles. Invalid geometry is not silently discarded; layer fails. The script does not yet acquire OSM or compile runtime tiles.

After acquisition, review output and reconcile D10 projection/frame and D04–D09 interfaces. Compile separate 3.84 km tile indexes using W04/R02 clipping, per-feature measure conservation and ID readback; establish official land mask from island polygons without joining clipped coast endpoints. Clip to pilot, not administrative polygon. Preserve fallback until coverage and seam checks pass. Use existing TerrainTiles, D04 water precedence and surface.project; D06 building visibility at <=2.1 km; D07 scale bands and distinct tunnel/ferry styling. No inferred deck elevations. Keep non-operational records separate. No duplicate provider building overlays. No PMTiles migration.

Fixed browser checks: Tórshavn harbour, Nólsoy ferry terminals, tunnel corridor/roundabout and Runavík/Strendur, coastline seams, 2 km and 10 km, pitch 0/30/45, progressive fallback outside pilot and on failed tiles, picking and territory navigation, source attribution and statistics isolation. Record compressed bytes, requests, decode/draw and cache bounds, cold/warm interaction timings at matching cameras; run existing mandatory built CI and relevant browser journeys. A successful staging run alone is not runtime acceptance. Only merge integrated runtime after D10 dependency, source licensing and validation gates are satisfied.

## First acquisition and correction

Run 46212887248 acquired 13 island polygons (2,845,390 compressed bytes) and 59 settlements (2,436 bytes), artifact 15290203561. Buildings and roads failed the exact WGS84 intersection check after the native service spatial query; DTM failed the initial pixel cap. The targeted follow-up reuses the two validated layers by hash, records all outside-envelope IDs explicitly with a rejection threshold, and permits an aligned raster of at most 4 million pixels and 60 km per axis. The first run success did not mean all layers passed. Follow-up results are pending.

## Second acquisition and independent continuation

Run 46213020203 / artifact 15290333442 reused islands and settlements and acquired 7,711 road records (1,496,551 bytes) and the aligned 30 m DTM (3,550,973 bytes). Building acquisition identified 4 invalid geometries and 45 outside-envelope records among 22,112 candidates. The follow-up retains up to 10 explicitly quarantined invalid building records and their original object IDs, without geometry repair or substituting outlines. All other layers retain their stricter rejection gate. The LAEA compiler reuses W04 tile clipping and validates clipped geometry measures and IDs. The Faroe location extends west of the original map origin; negative tile indices may be present and require D10 loader compatibility before runtime. OSM bridge/harbour/ferry source acquisition is separate and bounded. The job preserves staging outputs on its own branch, not main. Output indexes are staging contracts, not production loader registration.

## Preserved source snapshot — 29 November 2026

Acquisition, compilation and preservation run 46213519221 completed successfully. Artifact 15290419090 (18,226,722 bytes), preserved commit a214f6cbe19bc7d992a79ac17401f5a04a9c463f. Official buildings: 22,063 retained out of 22,112 candidates; 45 outside exact query envelope and 4 invalid original records (object IDs 10845, 10879, 10880, 35752) quarantined without repair. All four official vector indexes passed the staging compiler: 132 tiles each, 7,293,360 total compressed tile bytes; island 2,456,703, settlement 15,414, buildings 3,142,529, roads 1,678,714. The separate OSM source snapshot has 6 nodes, 769 ways and 10 relations; 87,527 compressed bytes; not yet compiled as a runtime overlay. Official elevation: 2,162,688 valid 30 m pixels; min -3.0366 m, max 827.7499 m, vertical datum still unconfirmed. No new source requests are required for these assets. The initial staging grid uses signed x indices -79 through -69 and y 257 through 268. The D10 overview currently uses a separate SVG camera; the mainland renderer is unchanged. Do not add these assets to a competing renderer or assume mainland IDs cover them. Offline tests verify the committed inputs and tile readback; source acquisition success does not equal runtime integration.

## Release policy

GitHub Actions validates every development commit. Reserve Vercel previews for consolidated user-visible milestones and production for validated merged releases. Do not request a new deployment for a source-only staging commit. Record exact deployed revision and user-visible behavior independently of CI.
