# D10 geographical continuity and D04 overview-water extension

Owner screenshots 29 November 2026: retain one continuous shared world, correct source proportions and relative positioning; remove the old Scandinavian sea-image footprint as the apparent edge of the world. Restore the header emblem, minimap viewport marker and compact default-camera reset. No per-commit Vercel deployment.

## Implementation candidate

- Original 173×236 statistical grid, IDs, map origin and projection unchanged. Nordic LAEA is equal-area, not equal-shape or equidistant. No manual rotation, scaling, relocation or new statistical coverage.
- Actual pinned Natural Earth v5.1.2 1:10m bathymetry bands (200/1000/2000/3000 m), bounded in existing map km, 4 km cell centres. The new 1078×1098 raster covers [-2288,-2036,2024,2356] km; counts [575794,194176,103726,147999,161949]. Values 0–4 are selected cartographic contour classes, not measured depths. Existing 1 km sea image overlays the expanded sea; no inland-water reclassification or invented depths. Outside the bounded sea image use the existing deep-blue background.
- Non-interactive grey context uses Natural Earth v5.1.2 1:110m countries, excluding the mapped Nordic units. Source is global; geometry is clipped at 35°S, safely outside the supported Nordic view, to avoid the antipodal LAEA singularity. This is a contextual map, not a navigable complete globe or statistical coverage expansion. The existing mainland rectangle and territorial detailed layers retain precedence. The geographic layer is optional; failure falls back to the existing rendering.
- Same overview raster and generalized territory outlines in minimap; viewport frame clamped inside the thumbnail even at coverage-wide zoom. Pointer mapping uses actual rendered bounds. Inline existing SVG emblem; compact camera reset preserves selection and lens state. Shared images no longer clamp territories to legacy mainland rectangle.
- Reproduce source-derived packet with `node tools/d04_extended_geography.mjs <source-directory> --check` using exact Natural Earth Git blobs listed in packet. Source file basenames under geojson/ at tag v5.1.2; source hashes validated in the CLI. Source licence: public domain (https://www.naturalearthdata.com/about/terms-of-use/). Context has no interaction or separate renderer.

## Area and position audit

Existing staging areas from north-atlantic.json: Greenland 2,154,380.96 km² vs published 2,166,086; Svalbard 62,080.92 vs historical SSB 61,022 (later SSB revisions use different figures); Faroe Islands 1,328.51 vs Faroese government 1,399; Jan Mayen 458.44 vs SSB 377 total (371 land + 6 freshwater). Differences reflect source coverage/generalization and definitions, not a demonstrated runtime scale factor. Particularly Jan Mayen requires higher-resolution authoritative coast reconciliation. Do not rescale polygon to match area. Reuse existing D10 and D04 assets; assess downstream clipping, coastal eligibility and staged detail before changing source geometry.

Sources: https://www.norden.org/en/information/facts-about-greenland ; https://www.ssb.no/114830/land-and-fresh-water.square-kilometres ; https://www.government.fo/en/foreign-relations/about-the-faroe-islands ; https://www.ssb.no/en/natur-og-miljo/areal/statistikk/areal-av-land-og-ferskvatn .

## Release gate

Candidate not yet accepted. Check exact-head GitHub Actions built/unit/browser reports, independent raster/source spot checks, source compiler parity, full-view and close-view desktop/mobile screenshots, terrain renderer and fallback behavior, context transitions and request/decoded-byte cost. Preserve existing D04 water precedence, D10 statistical domains and simulation sessions. Reconcile with #42 and #54 rather than creating a competing roadmap. No production merge or Vercel deployment while material geographical issues remain.
