# Scandinavian terrain handoff

The D10 Scandinavian branch adds three 15.36 × 15.36 km areas to the 3D terrain view. Stockholm–Nacka links the city to wooded hills and waterways. Bergen shows the harbour and mountains around the city. Møns Klint adds the chalk coast, woodland and farmland on eastern Møn. The tiles use the existing Nordic LAEA grid.

| Area | Centre, longitude and latitude | Elevation source windows | Prepared WorldCover | Shipped elevation | Shipped WorldCover |
| --- | --- | ---: | ---: | ---: | ---: |
| Stockholm–Nacka | 18.1300°, 59.3200° | 1,179,737 B | 194,571 B | 592,224 B | 204,031 B |
| Bergen | 5.3221°, 60.3930° | 1,014,402 B | 169,890 B | 592,224 B | 174,979 B |
| Møns Klint | 12.5346°, 54.9667° | 339,168 B | 47,334 B | 592,224 B | 46,049 B |

The three additions ship 144 elevation files and 48 compressed WorldCover files, 2,201,731 bytes before indexes. The cached WorldCover windows are 326,916 B, 322,155 B and 70,627 B respectively. These are file sizes. The upstream transfers use HTTP range windows and the sizes in the table do not measure the GDAL network traffic.

## Sources and geographic checks

- The Copernicus GLO-30 Public cloud-optimised distribution supplies all elevation cells and tile borders. The surface model includes buildings and vegetation, refers to EGM2008 and draws on 2011–2015 TanDEM-X acquisition with infill and editing. The pinned AWS objects and their dates, native grids, sample windows and SHA-256 values are in [elevation provenance](../../web/terrain/provenance.json). The renderer selects 480, 120 and 30 m sample spacing. The [Copernicus licence](https://documentation.dataspace.copernicus.eu/APIs/SentinelHub/Data/DEM/resources/license/License-COPDEM-30.pdf) requires the notices carried on the [terrain sources page](../../web/terrain/sources.html). [Copernicus DEM product details](https://doi.org/10.5270/ESA-c5d3d65)
- ESA WorldCover 2021 v200 supplies 2,359,296 classified 10 m cells in each area. The bounded windows, ETags, dates, exact class counts and checksums are in [WorldCover provenance](worldcover-provenance.json). All three grids have full coverage and zero unknown classes. The map uses the original class codes, including 80 for permanent water. In the new areas, class 80 supplies the water shape at widths up to 10 km. It covers 20.0% of Stockholm–Nacka, 22.0% of Bergen and 70.0% of the Møns Klint window. The classification provides no sea, lake or river subtype. WorldCover permits reuse under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) with credit and a description of changes. [ESA WorldCover data access](https://esa-worldcover.org/en/data-access)
- The existing Kartverket water layer supplies Oslo–Lillestrøm and Aurland. The new areas use the standard map outside tile coverage, at wider scales for land cover and when their tiles are unavailable. They carry no additional surveyed buildings, stream lines or transport networks. The coast and water classifications can be checked against finer national sources where they can be acquired and redistributed.

## Reproduce and validate

Use the `cx/d10-scandinavian-geography` branch in the `.tmp-d10` linked worktree and the repository's existing virtual environment with `requirements-terrain.txt`. The reference build used Python 3.14, Rasterio 1.5.2, NumPy 2.5.5, SciPy 1.18.1 and pyproj 3.8.0.

```powershell
$env:PYTHONUTF8 = '1'
python -m pipeline.terrain_pilot --offline --region stockholm-nacka --region bergen --region mons-klint
foreach ($pilot in @('stockholm-nacka', 'bergen', 'mons-klint')) {
    python tools/d05_landcover.py worldcover --offline --region $pilot --out data/prepared/d05
    python tools/d05_compile.py --region $pilot
}
python -m pipeline.terrain_pilot --check
node --test tests/elevation_tiles.mjs
python tests/run_unit.py
python -m pipeline check --mode built
```

The offline builders read checksum-checked source windows. Elevation windows live under `data/raw/terrain-pilot`. The Windows handoff retains the three new WorldCover cache and prepared folders under `data/raw/d10-worldcover`. Restore the pilot folders and the `cache` folders under `data/prepared/d05` before regenerating. A fresh checkout can fetch only the three new windows by dropping `--offline` from the first two acquisition commands. The compiler checks grid alignment, SHA-256 and original class counts before it writes tiles. The shipped elevation checks cover 384 tiles, 606 shared edges and 256 nested grids. The browser smoke suite includes journey 85 for keyboard entry from Canvas, the three picks, water and land samples, fallback outside coverage, tilt and the shared map URL.

`python tests/d10_probe.py` records app readiness, viewport transfer, retained tile and mesh bytes, mesh build and composition times, and settled redraws against local HTTP. Set `NORDICCIV_CHROME` to a local Chromium executable if Playwright's browser is unavailable. The probe uses SwiftShader at 1440 × 900. It measures a software-rendered lab session. Canvas remains the default and **Try 3D terrain** carries the shared view into WebGL. Browser capability and frame times vary with the device.

In one Windows Chrome 158 lab run after the water change, app readiness took 1.07 s for Canvas and 1.29 s for WebGL, with zero and three terrain requests at readiness. At 10 km, Stockholm requested 25 terrain assets with 598,521 B of encoded bodies. The water atlas occupied 884,736 B and the terrain mesh 1,735,984 B. Median time to the second painted frame was 81.7 ms. At 2 km the same tour reused the downloaded terrain assets and the median was 66.1 ms. Oslo's combined 10 km view used 1,788,341 B of terrain bodies and its redraw median was 178.5 ms. The renderer reported a Stockholm mesh build of 51.7 ms at 10 km and a running median Canvas composition time of 58.5 ms. The software browser did not expose GPU timing. These measurements cover viewport loading and drawing on loopback. Live network, hardware GPUs, other browsers and real-device touch performance need separate measurements.

## Delivery and remaining coverage

Scandinavian terrain is tracked in the existing NordicCiv Space. The North Atlantic preparation and runtime have separate pull requests. The new Scandinavian pilots can ship independently. Additional Swedish candidates include Göteborg and a northern inland landscape. For Norway and Denmark, source-backed vector shorelines and transport in the new areas would improve close views. Keep expansion bounded to the useful area and preserve each source's classification and licence.
