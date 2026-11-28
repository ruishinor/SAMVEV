# S02A — Bornholm ferry closure

Staging only. No runtime imports, shared state changes, engine dependency, deployment or merge. Starting revision: 2eee055931cefbb5d435f59f46192f6b09648791. The reference package is intentionally not the S01 contract; adapt it after S01 stabilizes.

## Play the exercise

Inspect Rønne, Ystad and Køge as three named port endpoints. Show two schematic connections; never draw a navigable sea route. Apply the hypothetical closure of Rønne–Ystad in both directions. Show destination-specific cost, reachable ports and counts within 120 and 360 minutes; keep the baseline visible. Compare holding the closure, resuming limited service with an assumed extra hour, and restoring normal service. Choosing Køge as a destination is an alternative trip, not a reroute to Ystad. Restart returns to baseline; replay an ordered action list to reproduce a state. No calendar, simulated clock, optimization objective or real-world incident is implied.

| Phase | Ystad cost | Køge cost | Reachable | Within 120 min | Within 360 min |
|---|---:|---:|---:|---:|---:|
| Baseline | 80 | 330 | 2/2 | 1 | 2 |
| Closed | Unreachable in model | 330 | 1/2 | 0 | 1 |
| Limited service (assumed) | 140 | 330 | 2/2 | 0 | 2 |
| Restored | 80 | 330 | 2/2 | 1 | 2 |

The nearest reachable selected destination changes from 80 to 330 minutes (+250); it is a different port, not a 250-minute delay to Ystad. No lost passenger trips or capacity are calculated. Costs are illustrative crossing-duration-based values; the operator's typical durations and the 2024 source observation have different vintages. Neither is a live schedule. Sassnitz, aviation, mainland access, transfers, frequency, queues, capacities, trip demand and weather are out of scope. An unreachable port means unreachable within the selected graph only.

## Sources and selection

Read at the pinned revision: README.md, docs/DATA_CONTRACTS.md, pipeline/build/infrastructure.py, web/data/infrastructure.json and web/data/transport.json. Natural Earth road/rail links are generalized hex adjacency, not verified junction-level routable geometry; ferry artwork is a selection. The commuting contract describes employment OD counts, not journeys, so no commuting flows are treated as graph edges. Municipal IDs and approximate endpoint map-frame coordinates are reused directly from transport.json. The full cities.json response was truncated; municipality IDs are the references already attached by the transport build, not independently revalidated against cities.json. No source geography downloaded. Two ferry connections selected from Statistics Denmark SKIB31 and SKIB32; original flow IDs and cache hashes in scenario.json. CC BY 4.0 attribution follows the repository's stated Statistics Denmark terms. Operator typical crossing duration checked on 2026-11-29: https://www.bornholmslinjen.com/timetable. No redistribution of timetable content beyond factual durations. The limited-service penalty and closure are scenario assumptions.

## Transfer and integration

- OpenTTD: separate path costs and allowed infrastructure; deterministic commands/replay (https://wiki.openttd.org/en/Development/Script/RoadPathfinder and https://github.com/OpenTTD/OpenTTD/blob/master/docs/desync.md).
- MATSim: stable nodes and links with explicit traversal attributes (https://www.matsim.org/doxygen/interfaceorg_1_1matsim_1_1api_1_1core_1_1v01_1_1network_1_1_link.html). No demand agents.
- SUMO: remove closed edges and recompute access (https://sumo.dlr.de/docs/Simulation/Routing.html). No traffic microsimulation.
- OpenSpiel: explicit legal actions, state transitions and replay (https://openspiel.readthedocs.io/en/latest/api_reference/state_legal_actions.html). No game engine import.

S01 adapter: map stable source port IDs and municipality IDs to S01 registry; use scenario ID, initial phase and action sequence as deterministic input. Derive graph overlays from phase without editing observed data. Render schematic links, closure state and origin/destination costs; null means no path in graph, never zero. Keep published counts in their existing separate panels. Do not use map-frame km as raw projected coordinates. Provide keyboard-accessible actions and a text equivalent of the map. Comparison is read-only; replay the same ordered actions. Keep S01 authoritative for shared state, persistence and schema. No browser integration was attempted here.

## Reproduce

From this directory, Node 18+ with no dependencies: `node test.mjs`. The reference module exports validation, legalActions, applyAction, replay, activeEdges, shortestPaths and evaluate. Dijkstra uses nonnegative integer minutes, bidirectional edges and stable ID ordering. Only Rønne-to-two-port outputs are intended for the player; arbitrary graph paths do not validate real transfer feasibility. Fixtures were manually specified before execution. The same function bodies passed 56 assertions in a JavaScript V8 isolate; Node CLI, full repository CI, browser rendering, and S01 adapter were not run in that isolate. No production code touched.
