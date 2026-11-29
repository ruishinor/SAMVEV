# D07 — Transport geometry

This first D07 change prepares transport-only tiles from W04 and R02. It does not change the renderer or download new geographic data. D06 has not yet been integrated on main at the inspected baseline (2eee055931cefbb5d435f59f46192f6b09648791). Reconcile the runtime work with D06 rather than introducing another detail loader.

Run tools/d07_transport.py with provider n50 or osm and the corresponding pinned staging directory. The branch workflow extracts the exact committed inputs. It checks input hashes, tile keys, fragment counts, source-part identities and output readback. The original manifests travel with the output. Tiles retain the original geometry, IDs, fragment numbers and native attributes.

- N50: Kartverket, CC BY 4.0. W04 revision d3cbcb5538474f970554f1fb0575d35d5df77b77.
- Herning: © OpenStreetMap contributors, ODbL 1.0. R02 revision c1b72f571972bfd37fa139605a50414f9970ca5e. See https://www.openstreetmap.org/copyright. Keep this database separate and available under ODbL when distributing it.
- Both use the existing 3.84 km LAEA tile grid. No PMTiles or new runtime delivery dependency.
- Each original source ID is scoped by its provider and snapshot. Tile parts are not separate infrastructure objects.

## Runtime handoff

Use D06's detail loader and the shared surface contract once available. Show major roads and rail at local scale; paths, local streets, station points and harbour details at neighbourhood/close scale. Keep ferry geometry separate from road geometry. For N50 use the original typeveg, vegkategori, anleggstype and medium attributes; for OSM retain highway, railway, man_made, bridge, tunnel, covered, layer and crossing tags. A positive layer or elevated medium is not a bridge. Underground and enclosed geometry must not be painted as normal surface roads. An explicit bridge geometry does not establish deck elevation. Show crossing points as mapped features, not inferred network connectivity.

The selected staging coverage does not certify complete replacement of Natural Earth links. The output index sets replacementCoverage=false. Do not remove legacy segments merely because a tile loaded. Require an explicit same-class replacement assessment, including boundary continuity and failure fallback, before suppressing any generalized link. Preserve existing statistical transport, commuting and airport/port layers. No routing graph.

Before merging runtime work, inspect fixed cameras and scale transitions in Oslo–Lillestrøm and Herning, including actual elevated/underground segments and quay/pier or crossing features. Measure requests, bytes, decode/draw times, picking and cache behaviour. Run existing validation on the integrated candidate. No browser results or completed D07 runtime are claimed by this preparation change.

## Runtime candidate

Reuses exact prepared blobs in web/terrain/transport (the .bin suffix prevents server-side gzip interpretation). Existing TerrainTiles cache, integrity checks, and surface projection; separate source indexes, source-scoped IDs and licences. Major roads and rail at up to 30 km, local roads and harbour details at 10 km, paths and crossing/underground traces at 3 km. Hover hit uses projected source segments; municipality selection is unchanged. No generalized link suppression because replacementCoverage remains false. New mandatory journey 76 covers both providers, scale bands and lens fallback. NVDB bridge/tunnel source detail is integrated separately below. No new source acquisition. CI and visual acceptance pending.

### NVDB extension

Original R02 bridge/tunnel tiles for Oslo–Lillestrøm and Aurland are reused with their own NLOD source manifests. 1,050 bridge and 22 tunnel geometry parts in Oslo–Lillestrøm; 38 bridge and 4 tunnel parts in Aurland. These are source geometry parts, not numbers of structures. Source classes remain separate from N50 elevated/underground lines. No deck height, physical tunnel volume, road topology or complete coverage is claimed. 187,678 compressed tile bytes; same bounded cache and 10 km visibility threshold.
