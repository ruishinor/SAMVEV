# Samvev naming transition

Owner decision, 30 November 2026: Samvev supersedes NordicCiv and WorldWeave. The product, compass, geography, licensing and publication boundaries are unchanged. The public repository remains `ruishinor/nordicciv`; the private companion and deployment project names are not migrated in this PR.

## Compatibility inventory

- Keep `nordicciv-compass.svg`, storage keys such as `nordicciv.experiment.v1`, `nordicciv.timed.v1/v2`, `nordicciv.allocation.v1`, simulation baseline `nordicciv/world+cities/v1`, environment variables `NORDICCIV_CHROME` and `NORDICCIV_AXE`, archive folder/ZIP names `nordicciv-<version>`, source-request identities and generated provenance fields. Renaming these would require separate compatibility assessment. Release manifest display name and current public PNG/CSV filenames use Samvev.
- Keep historical release verification, milestone codes (NC, D, SL, etc.), archived source receipts, dataset IDs, legal copyright names, mandatory notices, historical links and code comments where describing an earlier release. Current user-facing copy and active guidance use Samvev. No rights or ownership changes.
- Default-branch indexed searches for WorldWeave, World Weave, world-weave, world_weave, Nordic-Civ and nordic_civ returned no hits at the observation; NordicCiv/Nordic Civ results included documentation, code, generated data, historical references and URLs. Indexed search is not an exhaustive tree or all-ref scan; no claim of zero old references. Do not rewrite acquisition manifests or simulation scenario IDs simply to remove names.
- Production origin must remain stable; a new origin does not inherit localStorage/IndexedDB. Assess repository redirects, CI and Vercel Git integration, alias continuity, downstream dependencies and availability separately before any infrastructure migration.

## Reconciliation

Candidate based on main `55c9e5e38e39af97e6074c98345fb714bf520819`, retaining #77 and #78; overlapping `pipeline/__main__.py` and `web/js/ui/pedia.js` taken from current main and only their branding edited. Initial run 46344702372 passed unit/built steps; browser 85/88. Opening tests 33/37 still expected old brand; territory test 86 still expected the old Nuuk PNG filename. Assertions updated to the required new product identity without relaxing functional gates. Fresh CI required. Historical and source data publication holds remain unchanged.

Additional follow-up: the standing Copilot agent display name and guidance use Samvev; its filename remains stable. Camera uplink generator and source definition prose updated together with exact corresponding generated `about`, `publisher` and `description` strings; JSON structures checked for equality after these three intended substitutions, no geographic or retrieval metadata changes. The rebrand-only existing validation job records a case-insensitive tracked-text path/count inventory (not a failing zero-hit gate). Binary assets and archived branches are not recursively scanned by that step. Legacy archive names, storage, historical source provenance and old URLs remain intentionally stable.
