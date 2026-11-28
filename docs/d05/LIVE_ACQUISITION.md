# D05 — Live land-cover staging, 28 November 2026

## Integration starting point

Acquisition branch: `acquisition/d05-live-landcover`, descended from consolidated preparation `d75d4f286af2b458babc54191ba4263225e32221`. Asset and original source-header checkpoint: `dcbf136a19e766681d88be51bfb024455547b9f9`. This branch is staging only; do not merge its preparation baseline into current runtime blindly. Codex owns U-series, D04 and D05 runtime integration.

## Acquired files

All three WorldCover 2021 v200 pilots passed the bounded acquisition workflow and are stored in Git under `data/prepared/d05/`. The source is ESA WorldCover consortium, CC BY 4.0; include the attribution from `docs/d05/sources.json`, the licence link and notice of cropping and reprojection.

| Pilot directory | Shape (rows × cols) | Valid cells | Output bytes | Source window bytes | SHA-256 of aligned TIFF |
|---|---:|---:|---:|---:|---|
| herning | 1536 × 1536 | 2359296 | 203678 | 328685 | 1c40df4b3968a7fba67c0f0b07230fc76d5cd83f2736a68d864b8cdf6b295ae2 |
| aurland | 1536 × 1536 | 2359296 | 193322 | 373338 | e7545a21079aa8a8194e5a17ea597431ca0b8beaa256a3feddebb81d811f0954 |
| oslo-lillestrom | 2304 × 3072 | 7077888 | 499193 | 831179 | d97618f8fafbfb5f9729625ac189c9a6b60ff2ba7d17e0cf4f380a47bbcb5345 |

Each pilot directory contains `worldcover-10m.tif`, `worldcover-10m.json` (source, projection, input hashes, class counts), and `validation.json` (actual coverage and measured file sizes). The five original source windows and their JSON records are in `cache/<pilot>/`. Total aligned raster bytes: 896193; total compressed source-window TIFF bytes: 1533202. Exact GDAL HTTP wire transfer was not instrumented; these are measured disk sizes, not download sizes. HTTP range probes returned 206; no nationwide download or deliberate full-tile acquisition.

Original COG metadata in `worldcover-source-headers.json`: all five objects matched the ETag, Last-Modified and range object length recorded at acquisition; original nodata=0, EPSG:4326, uint8, north-up, 36000×36000, native spacing 1/12000 degree. Output nodata=255, 10 m Nordic LAEA, nearest native pixel-centre sampling; exact pinned D02 bounds and projection. All three output grids have 100% valid samples, zero unexpected source codes, and matching counts/hashes. This verifies product identity via publisher object paths and headers, not a signed release checksum or local classification accuracy. Original water class retained; no D04 water mask applied. Source period is 2021, not current land cover.

## Reuse without downloads

Use Python 3.11+ and the dependencies already documented in `docs/d05/README.md`. The branch's original utility is unchanged. From repository root:

```sh
python tools/d05_landcover.py worldcover --region herning --out data/prepared/d05 --offline
python tools/d05_landcover.py worldcover --region aurland --out data/prepared/d05 --offline
python tools/d05_landcover.py worldcover --region oslo-lillestrom --out data/prepared/d05 --offline
```

These commands regenerate from committed, hash-checked windows; do not run them unless regeneration is needed. Prefer the already validated TIFFs. Compare grid against current D03R/D04 before runtime conversion. Transfer the selected staging files and their provenance from this exact asset checkpoint rather than replacing current runtime. Preserve source codes; translate only at the established shared surface contract. WorldCover grassland is not necessarily pasture, tree cover is not individual tree positions, cropland is not field geometry. Codex reconciles mapped water at runtime. No browser loader, renderer, contract or application changes in this branch.

## Copernicus access

The public 2021 catalogue returned the three Herning products with the expected collection identifiers and date. Exact product IDs and native COG S3 paths are recorded in `data/prepared/d05/clms-asset-access.json`; the public catalogue response summaries are in `clms-catalogue-probe.json`. Data asset locators are `s3://eodata/CLMS/...`, not anonymous HTTPS download URLs. CDSE S3 access requires account-generated access and secret keys (https://documentation.dataspace.copernicus.eu/APIs/S3.html). No authenticated request was attempted, no CLMS raster was acquired; do not treat this as a 401/403 observation. No repeat catalogue requests needed for the known Herning items.

When credentials or independently verified native bounded TIFFs are available, acquire only pilot windows, record the actual catalogue collection, item ID, date and file hash, confirm native EPSG:3035 and 10 m spacing, explicitly distinguish recognised nodata from unexpected classes, and keep the products separate. The existing `raster` CLI's --year argument alone does not authenticate source identity. Do not use its nearest-neighbour 30 m output for continuous canopy density; add valid-pixel aggregation if a coarser TCD layer is actually needed. No CLMS coarser outputs were generated here. No Danish Marker geometry acquired or published.

## Recovery

- WorldCover acquisition: https://github.com/ruishinor/nordicciv/actions/runs/46190089593 ; artifact 15281262686, 2425775 bytes, expires 2026-12-28 21:09:46 UTC.
- Copernicus access: https://github.com/ruishinor/nordicciv/actions/runs/46190229385 ; artifact 15281019379, 2426558 bytes, expires 2026-12-28 21:10:58 UTC (contains WorldCover plus access records, not CLMS rasters).
- Original source metadata: https://github.com/ruishinor/nordicciv/actions/runs/46190329644 .
- All successful assets, crop windows, source records and checksums are durable Git files; neither artifact is required for recovery. The three workflow definitions are limited to the isolated acquisition branch. No runtime integration or production deployment performed.
