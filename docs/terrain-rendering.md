# Detailed terrain preview

The standard Canvas map stays on by default. To try the WebGL terrain preview, open the app with `?renderer=webgl`.
Add `&pitch=25` to tilt the camera; pitch is limited to 0–45 degrees. If WebGL 2 is unavailable or the context is
lost, the app returns to the standard map.

Canvas and WebGL use the same Nordic LAEA map coordinates. At broad views, the WebGL preview keeps the original
surface with one elevation per hex and a 6 km hex radius. If the local relief can't load, the preview also uses
this surface.

Copernicus GLO-30 elevation tiles add 480 m, 120 m and 30 m samples in Oslo–Lillestrøm, Aurland, Herning,
Stockholm–Nacka, Bergen, Møns Klint, Eidfjord and Ålesund. The source measures the surface, including vegetation and buildings, in
metres above EGM2008. At local views, the shaded relief and ground-cover patterns follow the elevation mesh.
The relief uses the 500 m colour tiles where available and keeps the 1 km image until those tiles arrive.

At widths of 10 km or less, the pilot areas use ESA WorldCover 2021 for 10 m terrain colours. As you zoom in,
mapped woodland and cropland gain distinct textures within their mapped areas. Seasonal landscape artwork
changes the colours of those two classes. The app keeps the existing ground patterns where WorldCover has no
samples or the detailed tiles have yet to load.

At widths of 10 km or less, the WebGL preview loads Kartverket N50 water and land classes in Oslo–Lillestrøm, Aurland, and the covered parts of Bergen, Eidfjord and Ålesund.
The 3.84 km tiles contain 10 m land and water samples and the mapped stream lines visible outside water polygons.
The preview uses the same samples for drawing, feature placement and picking. Sea uses the map plane. Inland water is
drawn on the terrain grid at the Copernicus surface height, which varies with source and interpolation.
Blue tones distinguish the sea and inland water mapped by N50. Stockholm–Nacka and Møns Klint use WorldCover's
permanent-water class where detailed tiles are available. Bergen, Eidfjord and Ålesund use that class where the N50 tiles have
no sample. The relief mask and hex map supply the water for wider views, Herning and places without detailed
water samples.

Terrain detail follows the visible map width: wider than 100 km uses the fallback; at 100 km the 480 m tiles are
available, at 30 km the 120 m level is used, and at 10 km the 30 m source level is selected. At 2 km and closer the
same 30 m source is the finest available; zooming further does not add source detail. The mesh is capped at 100,000
vertices: in a 1440 × 900 view it draws at 60 m spacing at 10 km and 30 m at 2 km. The actual mesh spacing is
reported in terrain stats. Missing or failed fine tiles blend to a loaded coarser tile and then to the existing hex
elevations. Coverage fades at pilot and tile edges. The land material carries through the transition.

The WebGL surface is drawn into the existing cached map. Municipality and regional borders, coastlines, city markers,
resource icons and selection outlines follow the sampled surface. At close zoom, settlement markers remain visible as
small map symbols at their settlement coordinates, with an 18 CSS-pixel radius cap. Symbols are drawn at land locations.
Mapped building outlines share the ground's daylight shading. Boundaries, routes and settlement symbols stay visible above them.
Existing roads and rail lines follow hex links and stop at water. Future crossings can supply a deck height to
`surface.project(x, y, heightM)`.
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

- `kind` is `land`, `water`, `unknown` or `outside`. `classificationSource` names N50, WorldCover, the relief mask
  or the hex map. `classificationCoverage` is 1 where N50 or WorldCover supplies the sample and 0 for the relief
  or hex fallback. `waterType` identifies the source water class when available. N50 takes precedence at each
  classified cell. Unknown N50 cells use WorldCover where it supplies a sample.
- `elevationM` is the sampled source surface and `renderElevationM` is the height used to draw and pick the surface.
  Legacy water uses a rendered height of 0 m, but its geographic elevation is unavailable (`null`).
  `normal` and `slopeDegrees` describe the rendered mesh triangle. The normal points up in map x, y, height axes.
- `coverage` is the weight of the loaded elevation tiles from 0 to 1. A partial blend with the hex elevation
  reports `elevationSource: copernicus-glo-30+world-hex`; the existing coverage value gives the Copernicus weight.
  `elevationResolutionM` is the finest tile
  spacing contributing to the triangle. `meshResolutionM` is the drawn grid spacing, or the radius for a hex fan.
- `landCover` describes the applied land-cover classification, with its source and resolution. N50 water takes precedence.
  When N50 says land and WorldCover says water, the shader keeps the prior ground colour; there is no illustrated
  cover in that valid WorldCover pixel. `material` names the actual ground or water material. `coverObservation`
  retains the WorldCover class, raw code and year independently, including over mapped water.
  `reliefResolutionM` describes the colour image. Cover resolution describes the source grid.

Unavailable values are `null`. The original `water` field still returns true for water and outside points, and
false for land. Unknown locations return `null`.

`window.__app.terrain.registerLayer({id, type, draw})` accepts future WebGL layers with one of these types:
`elevation`, `vegetation`, `buildings`, `agriculture` or `infrastructure`. The layer supplies its own source data
and draw function. The existing building and transport sources are listed below.

## Close-up map coverage by layer

Oslo–Lillestrøm is a 30.72 × 23.04 km reference area. Bergen has its own 15.36 × 15.36 km area. The
reference describes which layers a pilot can show. Each new pilot can use a different source or cover a
smaller area.

| Layer | Oslo–Lillestrøm | Bergen |
| --- | --- | --- |
| Elevation and land cover | GLO-30 elevation down to 30 m samples and ESA WorldCover 2021 v200 at 10 m. | Same elevation and land-cover sources. |
| Shoreline and inland water | Kartverket N50 at 10 m in the WebGL preview, with separate water classes. Aurland uses the same source. | Kartverket N50 from the Bergen municipal archive. WorldCover permanent water fills gaps. |
| Buildings | N50 areas, roof edges and points. Optional Overture footprints use a separate source and take precedence where their drawn coverage overlaps. | N50 building areas, points and roof edges from the Bergen municipal archive. The existing settlement symbols supply context outside the detailed area. |
| Roads and rail | N50 roads, rail and selected mapped water crossings. NVDB adds separate mapped bridge and tunnel records. The source index describes where the detail applies. | N50 roads, rail, a station, and selected mapped quays, floating piers and ferry lines from the same archive. The standard map network remains available. |
| Land use and economic areas | Selected N50 woodland, farmland, bog, industrial areas, quarries and mapped aerodrome features. | ESA WorldCover built-up and natural classes, plus Kartverket boundaries from 27 mapped industrial areas and three quarry parts. |

The published [elevation](../web/terrain/index.json), [land cover](../web/terrain/landcover/index.json),
[water](../web/terrain/water/index.json), [buildings](../web/terrain/buildings/n50/index.json),
[transport](../web/terrain/transport/n50/index.json), [landscape](../web/terrain/landscape/index.json) and
[economic area](../web/terrain/economic-areas/index.json) indexes list the applicable areas and source records.
The [Bergen source receipt](../data/prepared/bergen/source-manifest.json) identifies the municipal archive and
the staged water, building, transport and economic area files.

To prepare another pilot, use the existing Nordic LAEA frame and extend the matching source index and compiler.
The usual tile spans 3.84 km. Record the bounded area, source revision, licence and attribution, sampling units
and datum where applicable, stable feature IDs and file hashes. Keep the source coverage separate from the data
values so an unavailable tile stays distinguishable from known absence. Keep the higher-priority shoreline within
its verified area, then use the existing fallbacks. Describe crossings at the level mapped by the provider.

Check every added layer in Explore at 10 km and 2 km, with the same centre, angle and viewport across revisions.
Verify that the layer is visible where expected, that picking follows the drawn location, and that the Canvas map
still works when the WebGL preview or a tile fails. Include an edge of the pilot and a view outside it. Record the
tile requests, cache sizes, draw timings, source credits and any missing or inapplicable layers.

On revision `315ea811`, the 1440 × 900 WebGL review at 24° tilt drew 60 m mesh spacing at 10 km and 30 m at
2 km in both Lillestrøm and Bergen. Lillestrøm loaded 16 N50 water tiles at 10 km and reused four at 2 km.
Bergen used WorldCover water at both widths, with 12 and four active land-cover tiles respectively. The 2 km
Lillestrøm capture shows mapped building areas, roads and rail. The Bergen capture shows the harbour and
the lake from WorldCover. Both reviews ran in desktop Chromium with SwiftShader. Repeat with
`tests/terrain_review.py BASE_URL OUT_DIR --surface --case lillestrom` and `--case bergen`.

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

## Water and land cover comparison

Oslo, Lillestrøm, Aurland and Herning use the same map centres, 1440 × 900 viewport, 24° tilt and WebGL renderer
in all three columns. [Compare the 10 km views](visual/d04-d05-comparison-10km.jpg) or
[compare the 2 km views](visual/d04-d05-comparison-2km.jpg).
Run `python tests/terrain_review.py BASE_URL OUT_DIR --surface` to capture the same views.

Oslo’s harbour shows smaller islands, quays and inlets. The Lillestrøm views show the meanders east of town
and smaller channels around the lake. The Aurland views show the fjord edge and streams on the slopes.
Herning’s WorldCover classes distinguish built-up land, grassland and crops. Its water still uses the original map.

The repository serves 2,961,120 bytes of elevation tiles, 508,344 bytes of N50 tiles and 965,881 bytes of
WorldCover tiles, or 4,435,345 bytes of tile bodies across all three pilots. A fresh 2 km view requested
231,024 bytes in Oslo, 253,968 in Lillestrøm, 243,397 in Aurland and 217,351 in Herning, measured from the
browser’s resource timings. These figures cover terrain tile bodies. After visiting all four pilots, the decoded
tile caches held about 12.8 MiB together. The two active 10 m atlases together used up to 4.5 MiB of CPU
memory, with texture copies in WebGL. Returning to each 2 km view used the cached water and land cover tiles.

**Renderer decision.** Keep the standard Canvas map as the default. During short pans at 2 km, software-rendered
Chromium reported a 16.7 ms median between animation frames. The 95th percentile ranged from 66.6 to 83.4 ms
in the integrated preview, with the slowest interval at 133.3 ms. Decide again after matched 10-second pans at
2 km and 10 km on a hardware-accelerated desktop and a physical phone. Compare the 95th-percentile frame interval
against the previous WebGL preview, verify the phone’s controls and test a cold-load failure before changing the default.

## Bergen close-view comparison

In headless Chromium on Windows with the SwiftShader renderer, a matched 1440 × 900 view at 24° tilt showed
the detailed shoreline, quay shapes and separate road and rail lines. At 10 km, median redraw time rose from
95.0 to 116.1 ms. At 2 km it rose from 84.6 to 96.5 ms. The 95th-percentile drag interval stayed near 16.8 ms.
The slowest interval rose from 200 to 250 ms at 10 km and from 100 to 117 ms at 2 km.
The renderer accounted for a peak of 6.06 MB of decoded Bergen transport tiles and 1.79 MB of decoded N50 water
tiles. The active encoded transport tiles totalled 875 kB at 10 km and 433 kB at 2 km. These measurements come
from the software renderer. Hardware-accelerated desktop and physical phone timings remain unmeasured.

## Eidfjord close views

The 15.36 × 15.36 km pilot covers the head of Eidfjord and Eidfjordvatnet. The 30 m Copernicus source measures
the surface from about sea level to 1,618 m within the sampled window. N50 distinguishes the fjord, inland water
and streams. WorldCover 2021 gives the ground cover and fills water cells where N50 has no class. The extract
supplies 18 simplified building areas, 364 building points, 352 road parts, four quay parts and one mapped ferry
route part. It supplies one industrial area and two quarry areas. The map draws those boundaries as land use.
The pilot uses the same viewport loading, cache limits and standard-map fallback as Bergen.
[Eidfjord source and tile record](../data/prepared/eidfjord/source-manifest.json)

A matched Windows Chromium comparison used SwiftShader, a 1440 × 900 viewport, and 24° tilt. The 10 km view
showed the fjord, lake and road network separately. At 2 km the riverbanks and building shapes were visible.
Median redraw rose from 65.4 to 112.8 ms at 10 km and from 68.7 to 84.4 ms at 2 km. The drag interval at the
95th percentile was 16.8 ms in all four views. The slowest interval rose from 133 to 267 ms at 10 km and from
67 to 150 ms at 2 km. Peak decoded transport tiles were about 0.67 MB. Hardware and physical-phone timings
remain unmeasured. Repeat with `python tests/terrain_review.py BASE_URL OUT_DIR --surface --case eidfjord --profile`.

## Ålesund close views

The 15.36 × 15.36 km pilot covers central Ålesund and the nearby islands. The Copernicus source measures the
surface from about sea level to 649 m. The municipal N50 extract supplies 146 simplified building areas, 552
building points, 1,405 road parts, 38 quay parts, 25 floating-pier parts and three mapped ferry-route parts.
The renderer draws one industrial area and one quarry area as land-use outlines. N50 assigns a water or land
class to about 28% of the 10 m cells in the square. WorldCover supplies permanent water where N50 has no class.
[Ålesund source and tile record](../data/prepared/alesund/source-manifest.json)

Matched Windows Chromium views used SwiftShader, a 1440 × 900 viewport and 24° tilt. Median redraw rose from
65.4 to 99.7 ms at 10 km and from 73.0 to 83.8 ms at 2 km. The 95th-percentile drag interval was 16.8 ms in all
four views. The slowest interval rose from 133 to 233 ms at 10 km and from 67 to 167 ms at 2 km. Peak decoded
transport tiles were about 1.50 MB. Hardware and physical-phone timings remain unmeasured. Repeat with
`python tests/terrain_review.py BASE_URL OUT_DIR --surface --case alesund --profile`.
