# S02A2 — Three transport-corridor exercises

Staging only; no runtime, shared state, workflow, deployment or merge changes. Branch derives from S02A revision c03199953f00efe503f7004e460c3eda1b94fc49, whose reference.mjs is reused unchanged; source data pinned to 2eee055931cefbb5d435f59f46192f6b09648791. No separate engine. Node 18+; run from repository root:

```sh
git fetch origin
git switch --track origin/staging/s02a2-transport-corridors
node staging/s02a/test.mjs
node staging/s02a2/test.mjs
```

If fetch configuration excludes the branch, explicitly fetch refs/heads/staging/s02a2-transport-corridors into refs/remotes/origin/staging/s02a2-transport-corridors before switching. Existing local branch: git switch staging/s02a2-transport-corridors instead. No merge is required.

## Selected cases

| Exercise | Target baseline | Closure | Limited | Restored | Intermediate unchanged |
|---|---:|---:|---:|---:|---:|
| Oslo–Tromsø flight | 120 | 235 via Trondheim | 150 | 120 | Trondheim 70 |
| Oslo–Bergen rail | 390 | no path | 450 | 390 | Geilo 210 |
| Oslo–Stockholm rail | 321 | no path | 381 | 321 | Karlstad 156 |

All values minutes. Air detour = 70 + assumed 60 transfer + 105; alternative leg availability documented, not a verified itinerary. Rail service edges span multiple stops, are not physical tracks, and assume unaffected intermediate service can continue. No substitute road, rail or air itinerary implied. Limited service is a hypothetical extra traversal cost (30 air, 60 rail). A closure concerns the named selected service connection, not destruction of a station or airport. No actual closure is claimed.

## Sources and geography

Repository inspection: README.md, docs/DATA_CONTRACTS.md, pipeline/build/infrastructure.py, web/data/infrastructure.json and web/data/transport.json were inspected at the source revision in S02A; infrastructure and transport records were retrieved again and the current main matched the source revision. The infrastructure airport records provide actual IDs, municipality associations and coordinates; airport-wide 2024 passenger totals are deliberately not used to infer flows. Natural Earth rail links are generalized hex map art (2048 links), not a track graph. The transport export covers selected Danish aviation/ferries, not the requested Norwegian routes. Commuting describes workplace/residence pairs, not trips or route demand. Complete cities.json could not be retrieved (empty/truncated tool response). Rail municipality IDs use the existing NordicCiv country-prefixed code format but must be resolved against the complete municipality catalogue in S01. Minimal new source lookup: Avinor direct-route listings, publicly stated flight durations, Bane NOR F4 service, Vy approximate timings, SJ/Vy Stockholm service, independent Länstrafik GTFS-based example and five station anchors. Source URLs, access date, facts, assumptions and source IDs are in scenarios.json. No source bulk downloads. Timetable PDF screenshot failed; not used for numeric fixtures. Stockholm example uses HTML timetable dated 22 November for 8 December 2026, not a historical observed journey. Only factual durations and point references are extracted, not third-party timetable databases. Wikidata structured facts CC0; Länstrafik states GTFS Sweden 3 CC0; don't assert a blanket licence for other pages.

## S01 integration and UX

Present each as a separate selectable exercise. Inspect source and destination nodes; display baseline and scenario travel cost side by side; apply closure; compare holding, limited restoration, and full restoration; restart/replay ordered actions. Flight case also shows rerouting via Trondheim when the direct connection closes. Emphasize target cost and path before nearest-destination metric (intermediate destination may remain the nearest). Show null as no path in selected graph, not zero. Render schematic lines; no navigation-grade geometry. Air coords already use NordicCiv map-frame km. Rail coords use EPSG:4326 x=longitude, y=latitude; convert via existing projection helper before map rendering, never mix units. Rail station IDs are local stable keys with source pointers, not pre-existing registry entries. Air transfer state is co-located with ENVA and must be collapsed for display; keep both logical states in traversal. In this small graph the transfer edge charges exactly once on the alternate OSL–TOS path. Transfer state is not counted as an accessible destination. S01 owns shared state, persistence, contract and map overlays. No observed values are modified. Reuse S02A weighted edges (OpenTTD/MATSim), closure exclusion and recompute (SUMO), explicit actions and replay (OpenSpiel); no engine import. 

## Validation

Manually constructed fixtures across all three exercises executed against unchanged, retrieved S02A reference function bodies in V8: 168 assertions passed. Fixture cases include baseline, closure, hold, limited/full restoration, restart, reclosure, reverse traversal, illegal actions, negative costs, deterministic replay and immutability. Direct Node CLI, full CI, S01 adapter and browser rendering not tested in this execution environment. Full station/municipality resolution deferred to S01; no geographic routing or capacity claim. R01 full output not retrieved in this task; S02A's documented transfer patterns reused.
