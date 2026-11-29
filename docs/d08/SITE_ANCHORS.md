# D08 — Geographic site anchors (first integration)

Baseline inspected: `2eee055931cefbb5d435f59f46192f6b09648791`. The D06/D07 runtime layers were not on that main revision. This change does not add or acquire site geometries.

## Existing inventory

The exported files contain finite Nordic LAEA map coordinates for 687 resource records, 59 airports, 145 ports and 80 wonders (32 heritage sites, 16 national parks, 23 universities and 9 fixed links). The resource coordinates are rounded to 0.1 km by `pipeline/build/resources.py`; their source accuracy may be coarser.

- Powerplantmatching: 237 hydro, 7 pumped storage, 3 nuclear, 145 onshore wind, 26 offshore wind, 42 solar and 61 thermal records. Installed capacity in MW is not annual generation.
- Sodir: 101 producing field records. Coordinates are representative points of field geometries, not individual platforms. Values are the selected year's production.
- SGU: 20 metal and 45 industrial-mineral records. These are mine/quarry points, not pit outlines or production quantities.
- Airport coordinates come from OurAirports; passenger observations come from Eurostat.
- Port coordinates may be Natural Earth port points or matching settlement positions. The existing export does not distinguish these cases per row, so port artwork retains its generalized positioning.
- Wonders use reference points from the existing selected records, including representative points for parks, heritage components and fixed links. These are not their geographic extents.

## Rendering and interaction

At a hex radius of 42 CSS pixels, resource icons use their exported coordinates, with existing slot positioning for rows lacking finite coordinates. All resource records in a visible hex may compete for the existing screen-space collision check; the coarse per-hex limit and count badge no longer apply at this zoom. Existing filters, symbols, measured values, municipal attribution and cached hit locations are retained.

Airport and wonder symbols use their exported coordinates at the same zoom band (rounded to the existing quarter-pixel visibility bucket). Their screen-space sizes remain symbolic. Both their draw position and hit calculation use the existing terrain projection. Lower zooms retain existing placement and collision rules. No third-party visual assets or new network requests are introduced.

## Validation and limitations

The browser journey in `tests/journeys_sites.py` checks resource, airport and wonder positions in pitched views and captures fixed-camera screenshots plus existing performance counters. It is invoked by `tests/smoke_browser.py`. Validation results must be obtained from the workflow for the delivered revision.

The following are not implemented by this slice:

- Named facility footprints, turbine layouts, mines/quarries, port quays or industrial area boundaries linked to the resource records.
- Source-backed park boundaries and multi-component heritage extents.
- Offshore platform geometry distinct from field reference points.
- Site-specific refinement with D06/D07 detailed geometry. Associate features by stable source identity or explicit verified geographic linkage; proximity alone is not sufficient.
- Resolving overlapping source points or city banners in every view, or introducing new interaction/panel semantics.
- A measured before/after performance comparison or visual acceptance until the screenshots and timing results have been inspected.

No economic simulation, new statistical observations or statistical pipeline changes are included.
