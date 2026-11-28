# W06 — Herning field staging
Use Marker 2026 (SGAV), not Markblokke. Current-year agricultural declarations may change. This is not a cadastral map. Existing D05 grid, CRS, and WorldCover TIFF are read-only. No national download. WFS DescribeFeatureType, hits, bounded feature response; geometry and annual crop code only. No application IDs, business IDs, ownership or subsidy attributes retained. Identity is a geometry-derived hash, not a persistent publisher identifier.
 
## Run
```sh
python tools/w06_fields.py --out /path/to/private/w06
python tools/w06_fields.py --out /path/to/private/rebuilt --offline /path/to/private/w06/source-sanitized.json.gz
```
Use Python 3.12 with numpy, pyproj, rasterio and shapely 2. Report records response hashes, count, CRS, source year, geometry repair, overlaps, union coverage, raster class comparison and compressed/uncompressed bytes. The original response is not retained; sanitized bounded snapshot supports regeneration, subject to redistribution rights. Do not download again merely to rebuild.
 
## Rights
Official catalogue: https://arealdata.miljoeportal.dk/datasets/urn:dmp:ds:marker-2026 (not readable in the initiating session). Official acquisition guidance: https://www.lbst.dk/bedrift/arealer-og-ejendomme/kortdata/adgang-til-kortdata . Secondary licence confirmation: https://openlanddata.com/datasaet/marker/ (CC0 for WFS, not separately established for ZIP). Confirm the official exact-year WFS record before committing geometry to this public repository or uploading an artifact. Workflow publishes only the measured manifest, never raw or sanitized polygons while this remains unresolved. No claim of successful acquisition until workflow results confirm it.

## Integration contract
A separate staging JSON gzip with explicit Nordic LAEA metres, exact D05 clip rectangle, one feature per clipped field and tileXY references using existing 3.84 km map grid. Do not treat these indices as a new renderer contract. Preserve holes and multipart geometry. Use source boundaries to replace generic field patterns only where loaded; retain underlying effective land-cover material and existing water exclusions. Do not render pilot-clip edges as real field divisions. Do not infer dry land, crop species from unmapped annual codes, or current field condition. Use separate metadata for 2026 Marker versus 2021 WorldCover. Overlaps are measured and retained, not arbitrarily reassigned. No runtime modifications.
