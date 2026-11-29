# D10 historical snow and sea ice

Two archived USNIC IMS 4 km GIS GeoTIFFs, valid 00 UTC on 1 March and 1 September 2023, preserve original source classes and separate marine and terrestrial observations. GeoTIFF filename creation day precedes the valid day. Source: U.S. National Ice Center (2008), IMS Daily Northern Hemisphere Snow and Ice Analysis, G02156 Version 1, NSIDC, https://doi.org/10.7265/N52R3PMC. Subset: two daily 4 km v1.3 grids, nearest-neighbor Nordic LAEA reprojection, each territory bounding rectangle plus 100 km. See https://nsidc.org/data/g02156/versions/1 and https://nsidc.org/sites/default/files/g02156-v001-userguide_1_1.pdf. Not for operational use. Use attribution and preserve original source codes.

These are daily observations, not a snow climatology, not ice thickness, and not a permanent-ice or land-cover replacement. Snow class includes glacier surfaces; no seasonal-only inference. Rectangles include marine areas and potentially other territory. Do not sum as jurisdictional statistics. No runtime integration. Original source cache is retained; no routine downloads.

Acquisition: https://github.com/ruishinor/nordicciv/actions/runs/46214105917 . Archive 839770 bytes, SHA256 c516166097d5fda5268c1d40eaf596a27189bb40fcb03d8e9b6a821ce7c372e2. Offline verification: python -m tools.d10_verify_ims data/prepared/d10/ims-snapshots.
