"""Headless deterministic simulation for the municipality review scenario."""

from dataclasses import asdict, dataclass, replace
from typing import Iterable

from .baseline import ContentRef, Municipality, ObservedBaseline
from .codec import SimulationError, canonical_bytes, read_json, require_fields, sha256

SCENARIO_VERSION = 1
STATE_VERSION = 1
SAVE_VERSION = 2


@dataclass(frozen=True, slots=True)
class Scenario:
    id: str
    version: int
    municipalities: tuple[str, ...]

    @classmethod
    def load(cls, raw: bytes):
        document = read_json(raw)
        require_fields(document, "id", "version", "municipalities")
        if type(document["municipalities"]) is not list:
            raise SimulationError("Scenario municipalities must be a list")
        return cls(document["id"], document["version"], tuple(document["municipalities"]))

    def __post_init__(self):
        if type(self.version) is not int or self.version != SCENARIO_VERSION:
            raise SimulationError("Unsupported scenario version")
        if type(self.id) is not str or not self.id.strip():
            raise SimulationError("Scenario ID must be a nonempty string")
        if type(self.municipalities) is not tuple or not self.municipalities or any(
            type(value) is not str or not value.strip() for value in self.municipalities
        ):
            raise SimulationError("Scenario needs at least one municipality ID")
        if len(set(self.municipalities)) != len(self.municipalities):
            raise SimulationError("Scenario municipality IDs must be unique")

    @property
    def ref(self) -> ContentRef:
        return ContentRef(self.id, sha256(canonical_bytes(asdict(self))))


REFERENCE_SCENARIO = Scenario("municipality-review", 1, ("NO-0301", "SE-0180", "DK-101"))


@dataclass(frozen=True, slots=True)
class State:
    version: int
    baseline: ContentRef
    scenario: ContentRef
    seed: int
    order: tuple[str, ...]
    step: int = 0
    pending: str | None = None

    @property
    def current(self) -> str | None:
        return self.order[self.step] if self.step < len(self.order) else None


@dataclass(frozen=True, slots=True)
class Event:
    sequence: int
    step: int
    type: str
    municipality: str | None


class Simulation:
    def __init__(self, baseline: ObservedBaseline, scenario: Scenario, seed: int):
        if type(seed) is not int or not 0 <= seed < 2**32:
            raise SimulationError("Seed must be an unsigned 32-bit integer")
        for identifier in scenario.municipalities:
            baseline.municipality(identifier)
        # Hash each ID with the seed so ordering does not depend on a runtime PRNG.
        order = tuple(sorted(scenario.municipalities,
                             key=lambda identifier: (sha256(canonical_bytes([seed, identifier])), identifier)))
        self._baseline = baseline
        self._state = State(STATE_VERSION, baseline.ref, scenario.ref, seed, order)
        self._commands = []
        self._events = []
        self._emit("initialized", self._state.current)

    def observe(self) -> State:
        return self._state

    def current_municipality(self) -> Municipality | None:
        identifier = self._state.current
        return self._baseline.municipality(identifier) if identifier is not None else None

    @property
    def events(self) -> tuple[Event, ...]:
        return tuple(self._events)

    def _emit(self, event_type, municipality):
        self._events.append(Event(len(self._events), self._state.step, event_type, municipality))

    def apply_action(self, action: dict) -> State:
        require_fields(action, "type", "municipality")
        if action["type"] != "mark_reviewed" or type(action["municipality"]) is not str:
            raise SimulationError("Expected a mark_reviewed action with a municipality ID")
        identifier = action["municipality"]
        self._baseline.municipality(identifier)
        state = self._state
        if identifier != state.current:
            raise SimulationError("Only the current municipality can be marked for review")
        if state.pending is not None:
            raise SimulationError("A review is already queued for this step")
        self._state = replace(state, pending=identifier)
        self._commands.append({"type": "mark_reviewed", "municipality": identifier})
        self._emit("review_queued", identifier)
        return self._state

    def advance(self) -> State:
        state = self._state
        if state.current is None:
            raise SimulationError("The review is complete")
        if state.pending is None:
            raise SimulationError("Queue a review before advancing")
        self._state = replace(state, step=state.step + 1, pending=None)
        self._commands.append({"type": "advance"})
        self._emit("municipality_reviewed", state.pending)
        return self._state

    def serialize(self) -> bytes:
        return canonical_bytes(asdict(self._state))

    def state_hash(self) -> str:
        return sha256(self.serialize())

    def save(self) -> bytes:
        return canonical_bytes({
            "version": SAVE_VERSION,
            "inputs": {
                "baseline": asdict(self._state.baseline),
                "scenario": asdict(self._state.scenario),
                "seed": self._state.seed,
            },
            "commands": self._commands,
            "state_sha256": self.state_hash(),
        })


def replay(baseline: ObservedBaseline, scenario: Scenario, seed: int, commands: Iterable[dict]) -> Simulation:
    simulation = Simulation(baseline, scenario, seed)
    for index, command in enumerate(commands):
        try:
            if type(command) is dict and command.get("type") == "advance":
                require_fields(command, "type")
                simulation.advance()
            else:
                simulation.apply_action(command)
        except SimulationError as exc:
            raise SimulationError(f"Replay command {index}: {exc}") from exc
    return simulation


def load_save(raw: bytes, baseline: ObservedBaseline, scenario: Scenario) -> Simulation:
    document = read_json(raw)
    if type(document) is not dict or type(document.get("version")) is not int:
        raise SimulationError("Save version must be an integer")
    if document["version"] == 1:
        require_fields(document, "version", "baseline", "scenario", "seed", "commands", "state_sha256")
        document = {
            "version": SAVE_VERSION,
            "inputs": {key: document[key] for key in ("baseline", "scenario", "seed")},
            "commands": document["commands"],
            "state_sha256": document["state_sha256"],
        }
    if document["version"] != SAVE_VERSION:
        raise SimulationError("Unsupported save version")
    require_fields(document, "version", "inputs", "commands", "state_sha256")
    inputs = document["inputs"]
    require_fields(inputs, "baseline", "scenario", "seed")
    if inputs["baseline"] != asdict(baseline.ref):
        raise SimulationError("Incompatible observed baseline")
    if inputs["scenario"] != asdict(scenario.ref):
        raise SimulationError("Incompatible scenario")
    if type(document["commands"]) is not list:
        raise SimulationError("Save commands must be a list")
    simulation = replay(baseline, scenario, inputs["seed"], document["commands"])
    if simulation.state_hash() != document["state_sha256"]:
        raise SimulationError("Save state hash does not match replay")
    return simulation
