# Detailed terrain preview

The standard Canvas map stays on by default. To try the WebGL terrain preview, open the app with `?renderer=webgl`.
Add `&pitch=25` to tilt the camera; pitch is limited to 0–45 degrees. If WebGL 2 is unavailable or the context is
lost, the app returns to the standard map.

Canvas and WebGL use the same Nordic LAEA map coordinates. At broad views, the WebGL preview keeps the original
surface with one elevation per hex and a 6 km hex radius. If the local relief can't load, the preview also uses
this surface.

In the Oslo–Lillestrøm, Aurland and Herning pilots, Copernicus GLO-30 elevation tiles add 480 m, 120 m and 30 m
samples. They are surface-model heights, including vegetation and buildings, in metres above EGM2008; they are not
bare-earth lidar. At local views, the shaded relief and ground-cover patterns follow the elevation mesh. The relief
uses the 500 m colour tiles where available and keeps the 1 km image until those tiles arrive. Forest and field
patterns use the existing 1 km cover masks. Their tree and field shapes are illustrations.

The terrain uses the lighting already in the relief and brings out changes in slope smaller than the relief pixels
where elevation tiles are available. The local coast comes from the relief, and the 1 km hillshade mask also marks
larger inland lakes. The same mask controls which parts of the terrain you can see and pick. Existing water artwork
stays at ground level. Narrow rivers, small lakes and precise shorelines need finer water data.

Terrain detail follows the visible map width: wider than 100 km uses the fallback; at 100 km the 480 m tiles are
available, at 30 km the 120 m level is used, and at 10 km the 30 m source level is selected. At 2 km and closer the
same 30 m source is the finest available; zooming further does not add source detail. The mesh is capped at 100,000
vertices: in a 1440 × 900 view it draws at 60 m spacing at 10 km and 30 m at 2 km. The actual mesh spacing is
reported in terrain stats. Missing or failed fine tiles blend to a loaded coarser tile and then to the existing hex
elevations. Coverage fades at pilot and tile edges. The land material carries through the transition.

The WebGL surface is drawn into the existing cached map. Municipality and regional borders, coastlines, city markers,
resource icons and selection outlines follow the sampled surface. At close zoom, settlement markers remain visible as
small map symbols at their settlement coordinates, with an 18 CSS-pixel radius cap. Symbols are drawn at land locations.
Rivers, roads and rail lines stop where the local mask shows water. The existing road and rail lines follow hex links.
City banners, navigation, lenses and the minimap keep their existing paths.
Statistical lenses use the Canvas renderer so their colours remain unchanged. The optional renderer supports a
viewport as narrow as about 2 km on desktop or phone. The standard map keeps its existing zoom limit.

Terrain layers registered with `window.__app.terrain.registerLayer({id, type, draw})` receive a shared `frame.surface`
contract (version 2). Map coordinates are in kilometres, with x increasing east and y increasing south. Heights are
in metres. `project(x, y, elevationM)` uses the same camera and vertical scale as terrain picking. Leave the height
out to use the sampled elevation, or the map plane where elevation is unavailable. The frame reports the physical
LOD (`overview`, `regional`, `local`, `neighbourhood` or `close`) based on visible widths of 100, 30, 10 and 2 km.
Layers can still use `frame.project`, view, pitch and world.

`sample(x, y)` returns:

- `kind` is `land`, `water`, `unknown` or `outside`. `classificationSource` names the relief mask or the hex map.
- `elevationM`, `normal` and `slopeDegrees` describe the mesh triangle. The normal points up in map x, y, height
  axes. A water-plane height of zero is the current drawn level. Water level measurements are unavailable.
- `coverage` is the weight of the loaded elevation tiles from 0 to 1. `elevationResolutionM` is the finest tile
  spacing contributing to the triangle. `meshResolutionM` is the drawn grid spacing, or the radius for a hex fan.
- `landCover` gives the strongest available cover mask or the hex cover class, with its source and resolution.
  `reliefResolutionM` describes the colour image. Cover resolution describes the source mask, even at close zoom.

Unavailable values are `null`. The original `water` field still returns true for water and outside points, and
false for land. Unknown locations return `null`.

`window.__app.terrain.registerLayer({id, type, draw})` accepts future WebGL layers with one of these types:
`elevation`, `vegetation`, `buildings`, `agriculture` or `infrastructure`. This is an interface only; the preview
does not add individual trees, buildings, fields or transport features.

Run the focused checks with `python -m unittest discover -s tests -p test_webgl_terrain.py`. The visual capture script
includes `53-webgl-terrain-pitch`:
`python tests/visual_states.py BASE_URL OUT_DIR 53-webgl-terrain-pitch`.

The browser journey also checks failed WebGL initialization and a lost runtime context. `window.__app.terrain.stats()`
reports buffer upload time, CPU-side WebGL submission time and Canvas composition time separately. GPU time is reported
only when the browser supports `EXT_disjoint_timer_query_webgl2`; `gpuMedianMs` stays `null` when no GPU samples are
available.

The D03R comparison shows Oslo, Lillestrøm, Aurland, Herning and Bergen at matching map widths and centres.
Both sides use a 1440 × 900 viewport and 24° pitch. [View the comparison](visual/d03r-comparison.jpg)

Run `python tests/terrain_review.py BASE_URL OUT_DIR --composition` against each revision to repeat the captures.
