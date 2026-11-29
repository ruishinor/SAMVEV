# D10 North Atlantic integration

Owner direction 2026-11-29: shared map is the primary experience. This candidate adds the four source-backed territories as a sparse static layer in the existing Canvas/WebGL composition, shared camera, search, profile panel, URL state and minimap. Mainland dimensions, IDs and home fit remain unchanged. Camera bounds extend independently; packet requests are viewport-driven or explicit selection-driven and reuse cached packets. Territorial geometry is overview-only, flat, and not a new hex grid. No territorial mainland-lens values or simulation are implied. The legacy companion remains temporarily for compatibility and existing validation; redirect/migration, detailed elevation/land cover, infrastructure, source fidelity and complete performance acceptance remain follow-up work. The manifest carries bounds and named-place index derived from the same source packets, checked in the compiler and unit test.

## Original companion implementation (retained)

A bounded navigable overview linked from the mainland Almanac. Four territories use their existing source-backed Nordic LAEA geometry, with separate view boxes to preserve the current mainland camera, hex IDs and simulation. Actual source coordinates and 25 named places, pan/zoom, keyboard and touch controls, a shareable territory/place URL, and per-territory population/source tables. Three other dependency/claim records remain listed without map geometry. No changes to national totals.

A small shared index and one selected territory packet are fetched on demand. Changing territory cancels an outdated request. A failed request retains the last successful map, with a retry control. Political affiliation and statistical reporting scope are displayed separately. The existing SVG companion overview is retained; the primary Canvas/WebGL renderer and mainland camera are unchanged.

The compiler consumes only the committed D10 source packets, validates source and population identity, and reuses the existing environmental clipping code. Preparation run 46211803819 passed. Its 66 glaciated-area records cover Greenland and Svalbard; no candidate inland-water polygons survived clipping. No implication of complete water, ice or settlement coverage. No measured elevation or new territorial hex/simulation layer.

Rebuild from the repository root with `python -m tools.d10_runtime` in the locked environment; `--check` compares every decoded packet with the compiled source data. Runtime has no external API requests. Tests check exact source hashes, land/environment validity, distinct statistical domains and browser interaction on desktop/phone. The branch-only preparation workflow is removed before integration. Mainland journey 80 and territorial journey 86 are retained together. Journey 86 checks independent requests, failure recovery, shareable locations and browser history, and writes measured resource timings and transferred bytes to `territorial-load-costs.json`.

Initial uncompressed payload sizes at revision `7f4fd99`: index 7,001 bytes; Svalbard 89,661; Jan Mayen 1,737; Greenland 553,700; Faroe Islands 10,397. These are stored UTF-8 bytes, not measured browser transfer or rendering times.

## Legacy navigation migration

`/territories/?entity=territory:FO&place=ne-place:1159146943` now opens the equivalent primary-map selection via a same-origin, allowlisted redirect. The bare legacy route opens Svalbard; unknown parameters fall back safely. Descriptive dependency/claim records are retained in the Almanac and population observations in the shared profile. Explicit selection failures retain the last successful profile and may be retried through search. No independent SVG map is required.
