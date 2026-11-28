# D06 — Norwegian building detail candidate

This branch uses the 48 original W04 tile blobs from d3cbcb5538474f970554f1fb0575d35d5df77b77. It does not merge the staging branches or change water, elevation, land cover or municipal statistics. The runtime index adds the existing map projection and preserves the W04 checksums. Files use the .bin extension so the gzip payload is decoded by the application.

The WebGL close view draws mapped N50 building areas as flat shapes on the terrain, and points as small symbols at widths up to 3 km. Roof edges are retained separately but not drawn. The existing settlement symbol is skipped only if a drawn building overlaps its anchor radius. Municipal banners and municipal click behavior remain separate; hover identifies the underlying mapped feature. The original source IDs survive tile clipping.

This first candidate ships the unchanged W04 infrastructure payload (5,556,306 compressed bytes, including unrelated transport records); only building records are retained after decoding. A building-only compile should follow if payload measurements justify it. N50 does not provide measured heights or cadastral footprints. Coverage is not established for individual buildings. The Canvas overview is unchanged.

Before merge: run existing validation and compare matched 2 km views in Oslo and Lillestrøm at pitch 0 and 45, pan across tile seams, verify municipal selection and fallback on missing tile, inspect source attribution, measure viewport payload, heap and interaction timings. Verify visible geometry versus the original source. The terrain overlay is not depth-occluded by the WebGL mesh, so steep or hidden slopes need review. Herning ODbL assets are not included. No acceptance result claimed before these checks.

## W05 reconciliation

Merged main revision `dcdbf3d479e33fffc3965256bbaf901e512fb47d` (PR #23) is an ancestor of this candidate. The W05 surface and water/land-cover tests are preserved; journey 73 is now mandatory for release validation. All 48 original W04 runtime tile blobs match the staged W04 blobs now on main. Buildings use the existing rendered terrain placement and land classification; no geographic elevation or source metadata is derived from their geometry. The bounded building gzip decoder is separate from the bounded WorldCover decoder because the payload formats and limits differ. No W05 renderer changes were overwritten.
