# W02 — N50 additional feature staging

Branch-only work. Starting revision: 2eee055931cefbb5d435f59f46192f6b09648791, verified descendant of f7c3e23cf006a57c64ada67735331673d36de745.

## Source recovery

Use the 15 archives named in the two D04 acquisition reports, totaling 96,850,418 bytes. The reports and finalization hashes are pinned in main. The original D04 acquisition run 46181266975 uploaded processed water geometry (artifacts 15278215141 and 15277302574), not the archive cache. Finalization run 46181553623 produced water-only artifact 15277327886. The previous implementation recovered and verified the original archives in the local worktree under data/raw/d04-n50-source. Those bytes were not attached or mounted in this session.

Run from the repository root with Python 3.12, Fiona/OpenFileGDB, pyproj, Shapely 2, rasterio and NumPy:

```sh
python tools/w02_n50_features.py --archives data/raw/d04-n50-source
```

Only if originals are absent, add --recover. It uses the preserved Geonorge FGDB Atom feed and exact recorded filenames, checks the original report hashes, then checks each ZIP's byte count and SHA-256 before processing. Changed snapshots are rejected. No nationwide requests. No fallback to other sources.

## Integration specification (conditional on successful extraction)

Use the existing map bounds and Nordic LAEA conversion from D05 and D04. Exports are compressed WGS84 GeoJSON, matching D04 staging convention; retain source attributes, class, archive, layer, local FID and split-part ID. Do not assume the FID is globally persistent. Do not dissolve across sources or classifications. Coverage is not certified by the presence of municipality archives alone. Inventory and output counts are generated from the actual data, not product descriptions.

| Feature | 10 km view | 2 km view | Replacement rule / limitation |
| --- | --- | --- | --- |
| Roads and rail | Major mapped lines, appropriate class hierarchy | Mapped centreline detail | Replace existing abstract transport links only within verified pilot coverage and only for equivalent transport classes; no inferred lanes or routable topology |
| Bridges and crossings | Major mapped crossings | Mapped symbols/segments | Use actual source attributes/classes; a geometric road/water intersection is not a bridge; no inferred deck height |
| Buildings and structures | Built-up extents; selected symbols | Mapped building points, generalized polygons where present | Keep building symbols separate from building footprints; do not extrude invented heights or replace actual footprints with generalized N50 shapes |
| Forest and woodland | Mapped forest extents | Native boundary geometry | Constrain illustrative vegetation to mapped areas where appropriate; no tree positions inferred |
| Cultivated land and wetlands | Native mapped area classes | Native boundaries | Do not infer individual fields, pasture or crop types; keep WorldCover source values separate |

N50 is a 1:50,000 cartographic product. Close zoom enlarges existing geometry, not source resolution. Retain existing D04 water priority, elevation and D05 original source raster. Keep generic fallback outside independently confirmed coverage; do not write web/ assets or introduce a new surface contract. Review actual class distributions, edge duplicates, coverage and scale suitability before runtime integration. Herning remains out of scope.

## Completion criteria

Actual generated sources.json and both coverage.json reports, staged geometry files, verified hashes, read-back validity and exact-pilot bounds. The utility and these notes are preparation only until that run succeeds; do not count a missing feature as zero or a missing output as completed acquisition.
