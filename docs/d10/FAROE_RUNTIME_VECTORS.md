# Faroe runtime vector packages

Existing staged LAEA tiles have been published byte-for-byte under `web/terrain/territories/faroe/`, with nonempty descriptors, explicit level zero and .bin paths for bounded gzip decoding. No network acquisition or new geometry. Run `python -m tools.d10_faroe_runtime --check` for exact staged/published content, hashes, descriptor equality, extent and geometry validation.

Data from the Faroese Environment Agency, Umhvørvisstovan:
- Oyggjar and Bygdir, downloaded 29 November 2026 at 01:49 UTC.
- Bygningar, downloaded 29 November 2026 at 01:57 UTC.
- Vegir 1.999 og undir, downloaded 29 November 2026 at 01:50 UTC.
- [Terms and conditions](https://www.foroyakort.fo/um-foeroyakort/terms-and-conditions-in-english). Not nautical charts; no endorsement.

This is a bounded pilot with source inventory and readback validation, not a replacement-coverage claim. Geometry remains in absolute LAEA metres. The source index has negative x tile indices; preserve them. The largest building tile is 1,084,242 compressed bytes; its decode and cache must be bounded. Rendering, elevation datum confirmation and performance acceptance remain independent. Raw and published copies share blob identity.
