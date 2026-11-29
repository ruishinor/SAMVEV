# S01 deterministic simulation

Run the municipality review from the repository root with Python 3.12 or later.

```sh
python -m pipeline.simulation demo --seed 42
python -m pipeline.simulation demo --seed 42 --save > s01-save.json
python -m pipeline.simulation replay s01-save.json
python -m unittest discover -s tests -p test_simulation.py -v
```

The demo queues and confirms a review for each of Copenhagen, Oslo and Stockholm. Seed 42 visits them in that order. Each confirmation advances one step. The output includes the final state, its SHA-256, the ordered events and the municipality records with their observed population and LAEA cell.

## Inputs and steps

- `ObservedBaseline.load(path)` reads `world.json` and `cities.json` from a built data directory. It indexes the existing `cities[].id` values and checks them against `world.counties[].geoid`. Each municipality carries its existing `cities[].cell` and `population`. A missing population remains `null`. The loader holds immutable records in memory and closes the files before simulation starts.
- `Scenario.load(bytes)` accepts a JSON document with `id`, integer `version` (currently 1) and a list of unique municipal IDs in `municipalities`. The CLI also accepts this file through `--scenario` before the subcommand.
- `Simulation(baseline, scenario, seed)` starts at step 0. The seed is an unsigned 32-bit integer. The review order is sorted by the SHA-256 of the canonical JSON pair `[seed, municipality_id]`, with ties ordered by ID. `observe()` returns an immutable state and `current_municipality()` reads the active municipality record.
- `apply_action({"type": "mark_reviewed", "municipality": id})` queues the current municipality. `advance()` confirms it and moves to the next step. A rejected command leaves the state and event log intact. Events carry a zero-based sequence number, a step, a type and a municipality ID.

## State, saves and replay

`serialize()` emits state schema 1 as UTF-8 JSON with sorted keys, ASCII escapes and no extra whitespace. `state_hash()` hashes those bytes with SHA-256. The baseline ID is `nordicciv/world+cities/v1`. Its content hash is computed from a canonical JSON object mapping each of the two filenames to the SHA-256 of its exact file bytes. The scenario hash covers its ID, version and municipality list.

`replay(baseline, scenario, seed, commands)` runs the saved commands through the same validation as live execution. The command list uses action objects and `{"type": "advance"}` records. `save()` emits version 2 with the input references, seed, commands and final state hash. `load_save(bytes, baseline, scenario)` verifies both references, rebuilds state and events by replay, and checks the resulting state hash. It also reads the version 1 fixture format, which stores the input fields at the top level. Saving a loaded version 1 session writes version 2. The checked-in fixtures cover migration during a pending review.

S01 carries forward the R01 synthesis's small headless state and action contract, stable atlas identifiers, and replay. The preserved Bornholm exercise records the OpenSpiel action-validation and OpenTTD command-replay references behind those choices. [R01 synthesis](https://chatgpt.com/space/page_01a6f4855c80819180fa1b42d4496eb4) · [S02A reference notes](https://github.com/ruishinor/nordicciv/blob/c031999/staging/s02a/README.md#transfer-and-integration)
