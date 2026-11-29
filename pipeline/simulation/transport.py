"""S01-compatible transport session contract. Graph calculations live in the shipped JS reference module.

A transport save identifies the frozen scenario packet (not live observed exports). The
municipality-review save format and its tests remain unchanged. This adapter independently
reconstructs the versioned state, ordered legal actions, events and save hash for parity.
"""
from .codec import SimulationError, canonical_bytes, sha256, require_fields, read_json

MODEL = "bounded-connectivity/v1"
MAX_ACTIONS = 256


def replay(raw: bytes, commands: list) -> dict:
    scenario = read_json(raw)
    if scenario.get("schema_version") != 1 or scenario.get("model_kind") != "bounded_simplified_connectivity":
        raise SimulationError("Invalid transport scenario")
    if type(commands) is not list or len(commands) > MAX_ACTIONS:
        raise SimulationError("Invalid command list")
    phase = scenario["initial_phase"]
    events = [{"sequence": 0, "type": "initialized", "phase": phase}]
    copied = []
    for command in commands:
        require_fields(command, "type")
        action = command["type"]
        if type(action) is not str or action not in scenario["transitions"][phase]:
            raise SimulationError("Illegal transport action")
        phase = scenario["transitions"][phase][action]
        copied.append({"type": action})
        events.append({"sequence": len(events), "type": action, "phase": phase})
    state = {"version": 1, "scenario_id": scenario["id"], "phase": phase, "step": len(copied)}
    return {"state": state, "commands": copied, "events": events}


def save(raw: bytes, commands: list) -> dict:
    scenario = read_json(raw)
    live = replay(raw, commands)
    identity = sha256(raw)
    return {"version": 2, "model": MODEL, "inputs": {
        "baseline": {"id": scenario["baseline_source_revision"], "sha256": identity},
        "scenario": {"id": scenario["id"], "sha256": identity}, "seed": 0},
        "commands": live["commands"], "state_sha256": sha256(canonical_bytes(live["state"]))}


def load(raw: bytes, document: bytes) -> dict:
    parsed = read_json(document)
    require_fields(parsed, "version", "model", "inputs", "commands", "state_sha256")
    if type(parsed["version"]) is not int or parsed["version"] != 2 or parsed["model"] != MODEL:
        raise SimulationError("Unsupported transport save")
    expected = save(raw, parsed["commands"])
    if canonical_bytes(parsed) != canonical_bytes(expected):
        raise SimulationError("Incompatible scenario or corrupt replay")
    return replay(raw, parsed["commands"])
