# W06 — Herning field staging

Marker 2026 (SGAV / LandbrugsGIS), not Markblokke, is the source. Current-year agricultural declarations can change. This is not a cadastral map. The established D05 pilot grid, CRS and WorldCover TIFF were read without changes. No national download.

## Preserved delivery

Data: `data/prepared/w06/herning/`. Acquisition and preservation completed in GitHub Actions runs [46199585653](https://github.com/ruishinor/nordicciv/actions/runs/46199585653) and [46199861646](https://github.com/ruishinor/nordicciv/actions/runs/46199861646). Asset checkpoint: `b4eb22acf87b9db1ae2c64fca2a4cd6ea0397670`.

| File | Bytes | Purpose |
| --- | ---: | --- |
| fields-laea.json.gz | 3,740,393 | 3,639 clipped field polygons |
| source-sanitized.json.gz | 2,045,652 | 4,293 geometry and crop-code records from bounded WFS query, for offline rebuild |
| manifest.json | 4,275 | Acquisition, source, processing and validation results |
| licence-verification.json | 1,096 | Exact official dataset and licence lookup |
| first-acquisition.json | 3,902 | Initial acquisition and validation before licence resolution |

The first runner generated validated geometry but did not publish it pending verification of redistribution rights. After CC0 confirmation, one bounded reacquisition was necessary to preserve it. The raw WFS response SHA-256 differs (both hashes recorded); both sanitized source and clipped geometry compressed SHA-256 values match the initial acquisition exactly. No other source acquisition or WorldCover regeneration occurred.

Source request: WFS DescribeFeatureType, hits, then bounded GetFeature; EPSG:25832, geometry and Afgkode only. No application IDs, business IDs, ownership or subsidy attributes are retained. Feature identity is a geometry-derived hash, not a persistent publisher identifier. Afgkode is the declared annual crop or land-use code; no speculative category mapping is applied.

## Reuse offline

From the repository root, use Python 3.12 with numpy, pyproj, rasterio and shapely 2. Prefer the already preserved assets. For regeneration:
```sh
python tools/w06_fields.py --out /path/to/rebuilt --offline data/prepared/w06/herning/source-sanitized.json.gz
```
Compare the regenerated asset hashes to manifest.json. The offline CLI does not acquire WorldCover or contact the WFS. The live acquisition utility and serialized polygon read-back were exercised on the runner. Independent offline regeneration passed in [run 46200286871](https://github.com/ruishinor/nordicciv/actions/runs/46200286871); both compressed assets and uncompressed payloads were byte-identical, and all 19 compared metrics matched. See `data/prepared/w06/herning/offline-validation.json`.

## Rights

Exact official Danish catalogue record `urn:dmp:ds:marker-2026` returned HTTP 200 and its associated licence is CC0 1.0. See licence-verification.json for the request, response hash and licence record. The applicable licence is https://creativecommons.org/publicdomain/zero/1.0/. Source credit: SGAV / LandbrugsGIS Marker 2026; clipped and reprojected by NordicCiv. Licence confirmation applies to the WFS acquisition, not a separately unverified nationwide ZIP.

## Validation

4,293 matched and returned features; 3,639 retained, 654 outside/boundary-only, 278 clipped. No invalid projected inputs; no duplicate geometries; no invalid serialized output. Union 139.655171 km² (59.1936% of pilot); overlap excess 2.288 m² across 35 pairs exceeding 0.01 m². Maximum tested inverse/forward coordinate error below 0.01 mm. The existing WorldCover hash was verified before comparison. At 10 m pixel centres, 988,801 cells are both declared fields and observed cropland, 407,920 field-only, 80,870 cropland-only. These are different source years and definitions, not a classification accuracy assessment.

## Integration contract

Separate staging JSON gzip with explicit Nordic LAEA metres, exact D05 clip rectangle, one feature per clipped field and tileXY references using the existing 3.84 km map grid. Tile references are bounding-box candidates, not a new renderer contract; filter by actual geometry when necessary. Preserve holes and multipart geometry. Use source boundaries to replace generic field patterns only where loaded; retain underlying effective land-cover material and existing water exclusions. Do not render pilot-clip edges as real field divisions. Do not infer dry land, crop species from unmapped annual codes, or current field condition. Use separate metadata for 2026 Marker versus 2021 WorldCover. Overlaps are measured and retained, not arbitrarily reassigned. No runtime modifications or merge.

The repository's general validate run 46199585607 failed in an existing browser journey because the growth map button was not visible within 30 seconds. W06 changes no application or browser-test code; the browser failure is recorded separately and is not resolved here.
