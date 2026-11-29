# S03 transport integration candidate

The four exercise definitions, expected fixtures and one graph evaluator originate in staging revision 22331cb118ac4b3d4267957ebec3d0e8e6c8b788. The graph evaluator is copied unchanged to the shipped extension and is the only transport graph implementation; the Python municipality-review model remains unchanged. The new transport-specific session adapter follows S01's versioned state, ordered legal commands, events, replay and content-bound save principles. Transport save documents are explicitly discriminated by model; they are not compatible with S01 municipality saves. The source baseline revision and exact scenario packet hash identify the frozen input; the graph has no random seed. Browser state hashes are canonical ASCII JSON with sorted keys. The Python transport adapter uses the existing S01 codec and independently reconstructs the transport state, commands, events and save hash; the tests compare all fixture command sequences and current municipality IDs. The JS graph evaluator remains the only runtime graph implementation. Station source IDs are still local anchors; no claim of physical network topology.

The lab is an integrated map mode (#simulation=...) rather than a separate page. Uses existing map projection, camera, dock, overlay and hash APIs. Schematic links are not routable geometry. Each scenario packet is fetched only when selected. No source observations or geography are modified. Local storage is scoped to scenario; replay displays recorded command prefixes using Step or Play/Pause without changing the current session or simulating elapsed time. No prediction, actual disruption, demand, capacity, service dependency or operational recommendation is implied.

Validation: tests/test_s02_transport.py invokes the original 224 reference assertions against shipped assets and checks session replay and incompatible/corrupt saves. Browser journeys 83–84 exercise four scenarios, actual controls, map selection, local persistence, replay, reset, hash entry, Council ownership and screenshots. Python/JS parity tests and exact-head browser acceptance must pass before release. Portable JSON saves are bounded to 64 KiB and do not contain executable code.

## S04–S08 first bounded vertical slice

S04: source-linked existing ports and airports (repository identifiers, municipality and coordinate parity), external approximate station anchors, documented service connections and explicit transfer assumptions. Original ferry observation IDs are separate from model costs. Source identity regression tests use checked-out exports. No physical routing topology or territorial service network asserted.

S05: compare the same selected destination across existing service phases, configurable cost threshold and limited-service penalty, selected-destination counts. No criticality inference.

S06/S08: experimental one-commodity stock and flow balance, user-set dispatch, consumption demand and initial stock; up to 24 abstract periods. Instant delivery if the graph cost is within threshold; unmet demand not backordered. Intervention and restoration periods explicit. Stock conservation and served/unmet demand tested. No calibration, actual capacity, travel-time logistics, forecast, network flow allocation or cascading model.

S07: bounded scenario editor for existing exercises only, versioned source-hash-linked portable JSON, local persistence, 16 KiB import limit, integer bounds, no arbitrary code. Separate from transport-session saves. Deeper S08 mechanics remain conditional on data and product readiness.

Experiment period previews use the existing map overlay with a labelled temporary phase and selected destination/path; they do not change the underlying session. Existing mobile journey 18 now requires all seven intentional navigation controls, each fitting the viewport with a 44px minimum touch target. Journey 83–84 additionally checks that preview does not alter the exercise state.

## S03 user journey refinement

Scenario introductions and starting locations are shown before actions. Replay is a temporary map and comparison view of the existing command history; leaving replay restores the current session. Playback is stopped on exit or scenario selection. No engine, save format, source data, or later experiment mechanics are changed. Browser journeys exercise keyboard Step, Play/Pause, restart replay, return to session, and unchanged session state on desktop and mobile.
