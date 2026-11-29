# D05/W06 landscape tiles

Offline compiler: `python tools/w06_landscape_tiles.py`. Reuses committed W02/W06 and D04 geometry. Output is a bounded, separately attributed boundary layer on the existing 3.84 km LAEA tile grid. No WorldCover material changes. W02 forest, cultivated, marsh and open land polygons are represented by their mapped boundaries; Marker 2026 agricultural polygons by distinct field boundaries. Source-scoped identifiers, classes and available dates are retained.

The compiler excludes artificial pilot perimeter edges before splitting lines, gives shared tile-edge lines one owner, measures length conservation, verifies source hashes, checks tile readback bounds and subtracts D04 N50 water geometry in Norwegian pilots. Herning requires runtime land classification guard; no Danish dry-land inference. No inferred crop type, trees, ownership or operations.

This staging branch may be developed independently of D07. Shared runtime wiring must use the latest integrated D06/D07 baseline. No runtime or performance acceptance is claimed before integration.
