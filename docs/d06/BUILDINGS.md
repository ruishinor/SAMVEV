# D06 — N50 building points, areas and roof edges

The pilot merged in PR #26. See [Buildings in Oslo–Lillestrøm, Aurland and Herning](OVERTURE.md)
for the current source options, building-only runtime tiles and viewport measurements.

The original pilot used 48 W04 tile blobs from `d3cbcb5538474f970554f1fb0575d35d5df77b77`.
The current runtime index preserves the source tile checksums and uses the same map projection.
Files use the .bin extension so the application decodes the gzip payload.

The WebGL close view draws mapped N50 building areas as flat shapes on the terrain, and points as small symbols at widths up to 3 km. Roof edges are retained separately but not drawn. The existing settlement symbol is skipped only if a drawn building overlaps its anchor radius. Municipal banners and municipal click behavior remain separate; hover identifies the underlying mapped feature. The original source IDs survive tile clipping.

The original mixed W04 tiles total 5,556,306 compressed bytes. The building-only tiles total
1,848,674 bytes. N50 building areas are generalized for a 1:50,000 map. The overview uses the
existing settlement symbols.

## W05 reconciliation

Merged main revision `dcdbf3d479e33fffc3965256bbaf901e512fb47d` (PR #23) is an ancestor of this candidate. The W05 surface and water/land-cover tests are preserved; journey 73 is now mandatory for release validation. All 48 original W04 runtime tile blobs match the staged W04 blobs now on main. Buildings use the existing rendered terrain placement and land classification; no geographic elevation or source metadata is derived from their geometry. The bounded building gzip decoder is separate from the bounded WorldCover decoder because the payload formats and limits differ. No W05 renderer changes were overwritten.
