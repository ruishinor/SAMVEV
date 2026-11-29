# SL-07 / assignment 05 — public service-function contract

Partial implementation, not a shipped Lab exercise. This contract is deliberately independent of ongoing SL-03 and SL-05 UI edits.

## Meaning and limits

DSB's [critical societal functions](https://www.dsb.no/ros-og-beredskap/samfunnssikkerhet-og-samordning/samfunnets-kritiske-funksjoner/) and [holistic municipal ROS](https://www.dsb.no/ros-og-beredskap/kommuner/helhetlig-ros-i-kommunen/) describe functional continuity and municipal preparedness context. Accessed 29 November 2026. Link and paraphrase only; no report or third-party dataset distributed. The project-local transport and supply-continuity identifiers are conceptual mappings, not official DSB taxonomy identifiers or a validated official assessment.

Version 1 accepts bounded fictional regional assumptions only. It rejects unsupported units, absent provenance, mismatched quantity units, unknown values not explicitly marked unavailable, actual facility identifiers, and numeric inputs presented as documented or inferred. Source records carry kind, source, date, coverage, rights and limitation. A source record does not prove its own claims: review publication and rights independently. Do not expose private inputs, real facility dependencies, geospatial targeting or executable imported code. Validation is a data contract, not authorization or access control.

The example compares explicitly assumed provision snapshots against an assumed threshold and demand. All numbers are fictional. The example does not estimate a real region's population, duration, actual service, recovery time or service dependency. Demand coverage is undefined at zero or unknown demand; zero provision remains zero; unknown stays null. There is no new routing or timing engine. A future adapter will take existing timed model results and keep their original units and horizon. No aggregation across unlike service units.

## Next integration gate

Reconcile after the active SL-03 and SL-05 changes. Mount a compact accessible card in the existing Lab, use retained public aggregate observation context only as context, not assumed provision. Add desktop/mobile journey coverage and record actual screenshots. Retain seven scenario packets, existing save/replay and shared renderer; do not claim an empirical dependency. The standalone contract and focused tests alone do not satisfy the full assignment acceptance.
