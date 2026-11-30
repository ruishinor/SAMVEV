# Project writing standard

Apply this to all copy in this project: UI, labels, tooltips, legends, charts, advisors, onboarding, error messages, generated descriptions, README, guides and documentation.

- Common conversational language only. Use plain English (or natural Norwegian Bokmål where appropriate). Say what the feature does or what the figure means.
- Avoid moralising, defensive, clinical, academic, consultant and AI-style language. Do not use phrases such as "reading honestly", "nothing is invented", "evidence-based", "evidence-led", "absence is not evidence of absence", or "trustworthy" to describe the product. Never suggest that other parts of the product could be made up.
- Name actual sources, figures, dates, measurements and test results instead of speaking about evidence or credibility.
- Explain what is included directly. Keep necessary qualifications about estimates, missing data, coverage and safety short and specific. Do not present estimates as published statistics or remove material source information.
- Use technical terms only where needed, and explain them in plain language. Preserve code identifiers, licence notices, quotations and historical records.
- Review the interface, generated descriptions and documentation before every release. Fix copy at its source and in shipped outputs. Do not make unrelated changes or use blind global replacements.

Examples:
- "Reading the map honestly" → "Map data and definitions"
- "Nothing is invented" → name the published sources.
- "Absence is not evidence of absence" → "The map includes plants above the listed minimum capacities."
- "Evidence-based observations" → state the actual finding.
- "Not integrated (missing coverage, not zero)" → "Data unavailable for this country."
- "Evidence ledger" → "Requirements and test results."

## Publication, rights and disclosure

The canonical repository is public by owner decision. Treat every commit, branch, pull request, issue, workflow log, artifact and deployed file as potentially public. Do not put confidential work in a branch of this repository. Use separately access-controlled storage or a private repository for unpublished material. Never change repository visibility without explicit owner approval.

- Preserve the current MIT grant for previously released software and the upstream usaciv copyright and permission notices. Do not add a blanket commercial-use restriction or change a licence without verifying the affected files, provenance, contributor rights and existing grants, and obtaining owner approval for consequential changes. Before publishing a new original component intended for different terms, agree its rights and explicit scope with the owner; until then keep it out of this public repository. Do not imply that a public fork, rebrand or commercial reuse is inherently unlawful.
- Maintain source-specific rights in the source registry, data manifests and Almanac. Record publisher, exact dataset/version, terms link, attribution, transformations and redistribution conditions. Verify downstream and intermediary rights; a public URL is not a redistribution licence. Keep OSM-derived databases distinguishable from other data, check ODbL attribution and applicable share-alike/access obligations before distribution, and never apply Samvev restrictions to third-party rights. Check bundled dependency notices and upstream notices in every distribution.
- Publish only the files and data needed for the intended audience. Review static web assets, direct JSON/tile downloads, exports, source maps, endpoints, release archives, preview deployments and CI uploads for unnecessary contents; an off-by-default layer is not an access control. Use a positive allowlist for a curated showcase or public demo package; never mirror internal work wholesale. Preserve public methodology, source attribution, limitations and enough technical explanation to understand the product.
- Keep private credentials, local environment files, raw restricted inputs, unpublished roadmaps, original working assets and internal assessments in access-controlled storage. Ignore rules are convenience only: they do not protect tracked files or history. Never put secrets in browser code, URL query strings, logs or manifests. If a credential is exposed, contain and rotate it, then agree any history remediation separately; do not reproduce it in reports.
- For future geospatial processing, economic/logistics models and simulation logic, decide before publication which implementation is needed by the client. Prefer build-time outputs or private server-side execution only where the benefit warrants the cost and the source is actually restricted. Keep necessary explanations of assumptions and limitations public. Minification, UI hiding and server execution with public source are not confidentiality controls.
- Keep Samvev exploratory and educational. Review combined infrastructure and resilience data for disclosure risks, including detailed real-world vulnerability assessments, operational dependencies and sensitive analytical combinations. Use bounded, aggregated or fictional scenarios when needed. Do not publish personal, restricted or unnecessary security-sensitive detail; retain ordinary public geography and useful public-interest information.
- At each release or new-source intake, inspect the changed files and intended publication surfaces, confirm rights and attribution, and record unresolved material questions privately. Review public artifact paths and retention; avoid uploading raw inputs or unnecessary diagnostic material. Use existing validation and targeted checks proportionate to the change; do not add unrelated release gates. Escalate uncertain redistribution, ownership or sensitive disclosures before publication; preserve required notices and reproducibility without exposing private working materials.

This section governs future work; it does not change existing licence terms or certify earlier publications.

## Product identity

Use Samvev for current public-facing product identity; NordicCiv is the former name and WorldWeave was superseded. Keep legacy storage keys, simulation baseline IDs, asset paths, repository and deployment identifiers, historical receipts, existing milestone IDs and licensing obligations intact unless a separately validated migration requires changes. Do not introduce visual redesign or change publication boundaries as part of naming work.
