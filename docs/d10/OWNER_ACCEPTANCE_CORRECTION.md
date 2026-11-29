# D10 owner acceptance correction

## Current checks

The mobile reset correction in `4c280b5` passed [GitHub validation](https://github.com/ruishinor/nordicciv/actions/runs/46291338766). The subsequent candidate moves the desktop minimap above its buttons and separates the mobile inspector restore button from the terrain control. The browser journey covers full and regional minimap views, desktop drag, mobile taps, keyboard reset, inspector restoration and the 2 km Nuuk and Tórshavn views. The [geographical continuity notes](GEOGRAPHICAL_CONTINUITY.md) describe the ocean, land and local detail changes. The findings below refer to earlier builds.

Recording 2026-11-29 (45.67 s) shows legacy map footprint, plain intervening ocean, absent geographic context, generalized territory fills and an intrusive bright minimap viewport cue. Latest Vercel production metadata identifies overview-only commit ee42ac4b, not the consolidated D10 branch. Do not claim fixes are live merely because a development commit exists.

Owner supersedes the previous always-visible viewport indicator: hide until both camera extents are at most 75% of the overview extent, before applying minimum size or clamping. Use a single muted 1 CSS px stroke without a halo or fill. Keep existing navigation and reset. Header compass and favicon now share a small-size static variant of the opening compass. The owner says top right; prior screenshots and recording locate the compass at top left. No arbitrary alteration of unrelated top-right controls.

Prior browser failures on #54 and #61 were caused by CSS uppercase inner_text used as expected DOM text after reset. Keep exact name assertion using text_content. Add focused boundary and rendered overview checks. Full validation and deployed-build visual comparison are separate release gates.

Unresolved: visually inspect the actual corrected map, including geographic context and legacy raster transition, local detail, mobile, marker contrast, keyboard alternatives and performance. Existing coarse data does not constitute global terrain coverage. Preserve all source observations, statistical domains and retained data. No manual deployment until consolidated acceptance.

## Actual prior-candidate screenshot inspection

Artifact 15320612547 from failed run 46287726087 includes desktop screenshots taken before the Tórshavn assertion failure. They confirm the new geography is actually drawn, but also show a distinct mainland water rectangle, an abrupt land-context coverage boundary, bright bathymetric bands and a partially clipped rightmost header action. The prior candidate is not visually accepted. Corrective changes: one expanded bathymetry raster at regional/overview scales; legacy sea texture fades in only for local views fully inside its coverage, preserving fallback and detailed local water layers. Subdue surrounding context colours without allowing coarse foreign polygons to overwrite detailed geography or inland water. Desktop national-yield row yields space before the primary actions. The existing rectangular boundary between detailed foreign land and generalized context is a residual limitation: higher-resolution source-aligned foreign land coverage/masks are needed for completely seamless cross-border detail. No arbitrary coastline scaling or artificial land fill. Recheck actual final screenshots.
