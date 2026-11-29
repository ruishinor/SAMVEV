# D10 geographical continuity and D04 overview-water extension

Owner screenshots 29 November 2026: retain one continuous shared world, correct source proportions and relative positioning; remove the old Scandinavian sea-image footprint as the apparent edge of the world. Restore the header emblem, minimap viewport marker and compact default-camera reset. No per-commit Vercel deployment.

## Implementation candidate

- Original 173×236 statistical grid, IDs, map origin and projection unchanged. Nordic LAEA is equal-area, not equal-shape or equidistant. No manual rotation, scaling, relocation or new statistical coverage.
- Actual pinned Natural Earth v5.1.2 1:10m bathymetry bands (200/1000/2000/3000 m), bounded in existing map km, 4 km cell centres. The new 1078×1098 raster covers [-2288,-2036,2024,2356] km; counts [575794,194176,103726,147999,161949]. Values 0–4 are selected cartographic contour classes, not measured depths. Existing 1 km sea image overlays the expanded sea using its original 60 km outer alpha fade; no inland-water reclassification or invented depths. Outside the bounded sea image use the existing deep-blue background.
- Non-interactive grey context uses Natural Earth v5.1.2 1:110m countries, excluding the mapped Nordic units. Source is global; geometry is clipped at 35°S, safely outside the supported Nordic view, to avoid the antipodal LAEA singularity. This is a contextual map, not a navigable complete globe or statistical coverage expansion. The existing mainland rectangle and territorial detailed layers retain precedence. The geographic layer is optional; failure falls back to the existing rendering.
- Same overview raster and generalized territory outlines in minimap; viewport frame clamped inside the thumbnail even at coverage-wide zoom. Pointer mapping uses actual rendered bounds. Inline existing SVG emblem; compact camera reset preserves selection and lens state. Shared images no longer clamp territories to legacy mainland rectangle.
- Reproduce source-derived packet with `node tools/d04_extended_geography.mjs <source-directory> --check` using exact Natural Earth Git blobs listed in packet. Source file basenames under geojson/ at tag v5.1.2; source hashes validated in the CLI. Source licence: public domain (https://www.naturalearthdata.com/about/terms-of-use/). Context has no interaction or separate renderer.

## Area and position audit

Existing staging areas from north-atlantic.json: Greenland 2,154,380.96 km² vs published 2,166,086; Svalbard 62,080.92 vs historical SSB 61,022 (later SSB revisions use different figures); Faroe Islands 1,328.51 vs Faroese government 1,399; Jan Mayen 458.44 vs SSB 377 total (371 land + 6 freshwater). Differences reflect source coverage/generalization and definitions, not a demonstrated runtime scale factor. Jan Mayen has now been reconciled using the authoritative J50 land polygon source described below. No polygons have been rescaled to match published areas. The other territorial area comparisons remain source/generalization limitations.

Sources: https://www.norden.org/en/information/facts-about-greenland ; https://www.ssb.no/114830/land-and-fresh-water.square-kilometres ; https://www.government.fo/en/foreign-relations/about-the-faroe-islands ; https://www.ssb.no/en/natur-og-miljo/areal/statistikk/areal-av-land-og-ferskvatn .

## Authoritative Jan Mayen coastline and integrated territorial detail

The Norwegian Polar Institute J50 Kartdata archive (2024-10-28, CC BY 4.0) was acquired through its public product attachment, not the unsupported cached-map query endpoint. The source archive SHA-256 is `c3e06833affc45d22a68aee32b19e32e3d3d482339bc03db29209816150e426d`. Retained source files, unchanged licence, original Natural Earth record and per-file hashes are in `data/prepared/d10/j50/`. The shared map links the original licence and source.

- 60 valid land polygons, source EPSG:32629, projected union 375.524193 km² (previous generalized geometry 458.436 km²; published total reference 377 km²). The difference is not a scaling correction. Definitions of land and freshwater may differ.
- The merged 314-feature environmental source is preserved. The effective Jan Mayen ice feature is clipped against J50 land: 244.004582 km² in retained source geometry, 208.969810 km² in runtime geometry. This is a cartographic mask reconciliation, not a new ice observation.
- The Jan Mayen overview relief uses only the intersection of retained sample coverage with J50 land at raster cell centres: 351 eligible cells, 335 painted, 16 missing or disputed. Newly mapped land with no retained samples remains unshaded. Runtime drawing additionally clips the image against the exact vector land.
- Jan Mayen detail retains 204 selected OSM features after coastline-line suppression and land-only feature clipping. Explicit crossing/port features preserve their mapped geometries. No new infrastructure, measurements or population observations have been inferred.
- Existing overview/detail and geographic continuity browser checks are combined; offline source integrity and compiler parity checks are retained. Temporary write-enabled compilation and acquisition workflows are removed after their successful retention commits.

Validation history: J50 acquisition run 46286227834; source retention run 46287037372; consolidated compilation run 46287573960 and generated commit 40b4619344b89a254409e41532f01a30bb553d8e. All focused compilation checks passed. Final exact-candidate built and browser gates still apply.

## Release gate

Candidate not yet accepted. Check exact-head GitHub Actions built/unit/browser reports, independent raster/source spot checks, source compiler parity, full-view and close-view desktop/mobile screenshots, terrain renderer and fallback behavior, context transitions and request/decoded-byte cost. Preserve existing D04 water precedence, D10 statistical domains and simulation sessions. Reconcile with #42 and #54 rather than creating a competing roadmap. No production merge or Vercel deployment while material geographical issues remain.
