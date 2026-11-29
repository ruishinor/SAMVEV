# D10 owner acceptance correction

Recording 2026-11-29 (45.67 s) shows legacy map footprint, plain intervening ocean, absent geographic context, generalized territory fills and an intrusive bright minimap viewport cue. Latest Vercel production metadata identifies overview-only commit ee42ac4b, not the consolidated D10 branch. Do not claim fixes are live merely because a development commit exists.

Owner supersedes the previous always-visible viewport indicator: hide until both camera extents are at most 75% of the overview extent, before applying minimum size or clamping. Use a single muted 1 CSS px stroke without a halo or fill. Keep existing navigation and reset. Header compass and favicon now share a small-size static variant of the opening compass. The owner says top right; prior screenshots and recording locate the compass at top left. No arbitrary alteration of unrelated top-right controls.

Prior browser failures on #54 and #61 were caused by CSS uppercase inner_text used as expected DOM text after reset. Keep exact name assertion using text_content. Add focused boundary and rendered overview checks. Full validation and deployed-build visual comparison are separate release gates.

Unresolved: visually inspect the actual corrected map, including geographic context and legacy raster transition, local detail, mobile, marker contrast, keyboard alternatives and performance. Existing coarse data does not constitute global terrain coverage. Preserve all source observations, statistical domains and retained data. No manual deployment until consolidated acceptance.
