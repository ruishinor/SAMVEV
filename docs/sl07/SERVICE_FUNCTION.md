# SL-07 / assignment 05 — public service-function contract

Candidate implementation in the existing Simulation Lab, pending integrated validation. The fictional example remains separate from actual transport observations.

## Meaning and limits

DSB's [critical societal functions](https://www.dsb.no/ros-og-beredskap/samfunnssikkerhet-og-samordning/samfunnets-kritiske-funksjoner/) and [holistic municipal ROS](https://www.dsb.no/ros-og-beredskap/kommuner/helhetlig-ros-i-kommunen/) describe functional continuity and municipal preparedness context. Accessed 29 November 2026. Link and paraphrase only; no report or third-party dataset distributed. The project-local transport and supply-continuity identifiers are conceptual mappings, not official DSB taxonomy identifiers or a validated official assessment.

Version 1 accepts bounded fictional regional assumptions only. It rejects unsupported units, absent provenance, mismatched quantity units, unknown values not explicitly marked unavailable, actual facility identifiers, and numeric inputs presented as documented or inferred. Source records carry kind, source, date, coverage, rights and limitation. A source record does not prove its own claims: review publication and rights independently. Do not expose private inputs, real facility dependencies, geospatial targeting or executable imported code. Validation is a data contract, not authorization or access control.

The example compares explicitly assumed provision snapshots against an assumed threshold and demand. All numbers are fictional. The example does not estimate a real region's population, duration, actual service, recovery time or service dependency. Demand coverage is undefined at zero or unknown demand; zero provision remains zero; unknown stays null. There is no new routing or timing engine. A future adapter will take existing timed model results and keep their original units and horizon. No aggregation across unlike service units.

## Existing Lab integration

The existing mounted advanced panel includes an expandable fictional service-continuity example. Inputs and applied results are separate; invalid values preserve the previous output. Blank values are explicitly unavailable, zero remains zero, and the population denominator is unknown. Provenance and applied quantities remain inspectable. The example is a snapshot comparison, not a second clock or new solver; it does not change the guided exercise, timed result, packet identities, saved sessions or observations.

The existing retained reference-context.json is read lazily through the shared loader. Only matching observation IDs with explicit CC BY 4.0 metadata are displayed in the separate context section; the example never uses them as inputs. The Hirtshals ferry observation is an annual combined-direction aggregate, not a per-period service capacity, real dependency or vulnerability. Public release review: only fictional aggregate values and already shipped aggregate transport records; no facility mapping, actual dependencies or rankings. The fixture cannot establish actual criticality, priority, recovery time or national service provision. Separate authorized analysis environments would require their own access and publication review.

Journeys 83–84 exercise zero, unknown, published context and unchanged guided state on desktop and mobile. No claim of fresh visual acceptance until the candidate checks complete.
