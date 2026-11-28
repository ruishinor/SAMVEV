# Milestone 4 — transport staging

Base: 2eee055931cefbb5d435f59f46192f6b09648791. No runtime or existing data changes.

Run `node staging/m4-transport/build.mjs` from the repository. The source rows are transcriptions of published facts, not original response bytes. The source manifest records the publication, table, page, definition, selection, and limitations. Original PDF hashes and reuse terms are not established. Avinor page screenshot could not be retrieved; recheck table 6 against the original before integration.

## Coverage
23 new 2024 airport-pair observations (11 Norwegian domestic, 10 Swedish domestic, 2 international) at 22 existing airports. No existing airport-pair duplication. Danish country aggregates overlap international airport pairs. No directional breakdown is supplied in these source tables; the metadata uses direction: unspecified, with the original wording in direction_note. All 23 values were independently rechecked on 2026-11-29. The preceding staging commit passed GitHub Actions run 46202213163 (built checks, not the standalone staging script). No zero inference for unlisted pairs. Avinor's terminal passengers include transfer; do not interpret as unique people or compare as harmonized movements. Existing airport positions and municipality associations reused, not independently surveyed.

## Integration contract
The staged packet reuses transport schema 1 node/flow shape. `directed:false` means no directional split available in these source tables; it must not automatically display "both directions" unless the table definition confirms that. Source titles, publisher, year, unit, source definition and selection must be shown dynamically. Current transport panel hardcodes Statistics Denmark, rounded thousands, and both-directions text; update narrowly in a later runtime task. Keep airport-to-country and airport-pair observations separate; do not aggregate together. Source rows have no original response hashes; do not insert fabricated file manifest entries.

## Remaining source gaps
- Eurostat avia_par_no, avia_par_se and avia_par_dk: use annual airport-pair reporting datasets for more comprehensive coverage, choose a documented transport measure, preserve source flags, and avoid double counting counterpart reporting. Direct API request failed DNS in local runtime; web retrieval also unavailable. SSB 08509 and 08510 are closed in 2022, unsuitable for 2024 passengers. SSB 08511 measures aircraft movements and seats, not passengers.
- Maritime: preserve the existing SKIB31/SKIB32 rows; acquire additional exact route/port-pair passenger or freight records, not mar_pa_aa or mar_go_aa throughput. No new maritime observations acquired.
- Rail: SSB 13300 (https://www.ssb.no/en/statbank1/table/13300/) has regional boarding/alighting data; retain the actual statistical regions and distinguish boarding counts from city or station pairs. No response acquired.
- Commuting: baseline domestic exports contain 2,981 NO, 4,268 SE, 3,066 DK directed municipal relationships; the cross-border packet contains two approved 2023 Øresund regional observations. No new cross-border source cells or permissions verified; do not infer route/mode or expand existing approval.
- Freight: no newly acquired OD cells; national throughput totals are not substitutes.
- Source/release checks require original downloads, absent in repository. Full CI is separate from focused staging verification.

Do not merge or publish runtime changes from this branch until outstanding source checks and UI contract changes are complete.
