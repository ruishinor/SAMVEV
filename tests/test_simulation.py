"""S01 acceptance checks against a small fixture and the shipped exports."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from dataclasses import FrozenInstanceError, replace
from pathlib import Path

from pipeline.simulation import (
    REFERENCE_SCENARIO,
    Event,
    ObservedBaseline,
    Scenario,
    Simulation,
    SimulationError,
    load_save,
    replay,
)
from pipeline.simulation.codec import canonical_bytes, sha256

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = Path(__file__).with_name("fixtures")
IDS = ("DK-101", "NO-0301", "SE-0180")
COMMANDS = [{"type": "mark_reviewed", "municipality": IDS[0]}, {"type": "advance"},
            {"type": "mark_reviewed", "municipality": IDS[1]}]
EVENTS = (
    Event(0, 0, "initialized", IDS[0]),
    Event(1, 0, "review_queued", IDS[0]),
    Event(2, 1, "municipality_reviewed", IDS[0]),
    Event(3, 1, "review_queued", IDS[1]),
)


class SimulationTests(unittest.TestCase):
    def setUp(self):
        self.data_dir = Path(self.enterContext(tempfile.TemporaryDirectory()))
        world = {"grid": {"cols": 3, "rows": 1}, "owner": [0, 1, 2],
                 "counties": [{"geoid": identifier} for identifier in IDS]}
        cities = [{"id": identifier, "cell": index, "population": population}
                  for index, (identifier, population) in enumerate(zip(IDS, (671714, 728714, None)))]
        (self.data_dir / "world.json").write_bytes(canonical_bytes(world))
        (self.data_dir / "cities.json").write_bytes(canonical_bytes(cities))
        self.baseline = ObservedBaseline.load(self.data_dir)
        self.scenario = REFERENCE_SCENARIO

    def test_live_execution_and_replay_produce_same_canonical_state_and_events(self):
        live = Simulation(self.baseline, self.scenario, 42)
        start = live.observe()
        live.apply_action(COMMANDS[0])
        live.advance()
        live.apply_action(COMMANDS[2])
        rebuilt = replay(self.baseline, self.scenario, 42, COMMANDS)
        self.assertEqual(start.order, IDS)
        self.assertEqual(start.step, 0)
        self.assertIsNone(start.pending)
        self.assertEqual(rebuilt.serialize(), live.serialize())
        self.assertEqual(live.state_hash(), "daf8362aa779fc54913b3781d0436a6714e537e79ac9d10d5025e49d0bdc2e6c")
        self.assertEqual(live.events, EVENTS)
        self.assertEqual(rebuilt.events, EVENTS)
        self.assertEqual(live.current_municipality().id, IDS[1])
        self.assertEqual(live.current_municipality().population, 728714)
        different = Simulation(self.baseline, self.scenario, 0)
        self.assertNotEqual(different.observe().order, start.order)

    def test_rejected_actions_leave_state_events_and_save_unchanged(self):
        sim = Simulation(self.baseline, self.scenario, 42)
        for action, message in (
            (None, "Expected fields"),
            ({"type": "skip", "municipality": IDS[0]}, "mark_reviewed"),
            ({"type": "mark_reviewed", "municipality": False}, "municipality ID"),
            ({"type": "mark_reviewed", "municipality": "NO-9999"}, "Unknown municipality"),
            (COMMANDS[2], "Only the current"),
            ({**COMMANDS[0], "value": 2}, "Expected fields"),
        ):
            with self.subTest(action=action):
                before = (sim.observe(), sim.events, sim.save())
                with self.assertRaisesRegex(SimulationError, message):
                    sim.apply_action(action)
                self.assertEqual((sim.observe(), sim.events, sim.save()), before)
        with self.assertRaisesRegex(SimulationError, "Queue a review"):
            sim.advance()
        request = COMMANDS[0].copy()
        sim.apply_action(request)
        pending = sim.save()
        request["municipality"] = IDS[2]
        self.assertEqual(sim.save(), pending)
        with self.assertRaisesRegex(SimulationError, "already queued"):
            sim.apply_action(COMMANDS[0])
        self.assertEqual(sim.save(), pending)
        for identifier in IDS:
            if sim.observe().pending is None:
                sim.apply_action({"type": "mark_reviewed", "municipality": identifier})
            sim.advance()
        self.assertIsNone(sim.current_municipality())
        with self.assertRaisesRegex(SimulationError, "complete"):
            sim.advance()

    def test_scenario_and_seed_validation(self):
        scenario = Scenario.load(b'{"version":1,"municipalities":["DK-101"],"id":"single"}')
        self.assertEqual(scenario, Scenario("single", 1, ("DK-101",)))
        with self.assertRaisesRegex(SimulationError, "Unknown municipality"):
            Simulation(self.baseline, replace(scenario, municipalities=("NO-9999",)), 42)
        for invalid in (
            b'{"id":"x","version":true,"municipalities":["DK-101"]}',
            b'{"id":"x","version":1,"municipalities":["DK-101","DK-101"]}',
            b'{"id":"x","version":1,"municipalities":[]}',
            b'{"id":"x","version":1,"municipalities":{"DK-101":true}}',
            b'{"id":"x","id":"y","version":1,"municipalities":["DK-101"]}',
        ):
            with self.subTest(invalid=invalid), self.assertRaises(SimulationError):
                Scenario.load(invalid)
        for seed in (False, -1, 2**32, 42.0):
            with self.subTest(seed=seed), self.assertRaisesRegex(SimulationError, "Seed"):
                Simulation(self.baseline, self.scenario, seed)

    def test_save_load_and_v1_migration_preserve_pending_action(self):
        legacy = (FIXTURES / "s01-save-v1.json").read_bytes()
        current = (FIXTURES / "s01-save-v2.json").read_bytes()
        v1 = load_save(legacy, self.baseline, self.scenario)
        v2 = load_save(current, self.baseline, self.scenario)
        self.assertEqual(v1.save(), canonical_bytes(json.loads(current)))
        self.assertEqual(v1.serialize(), v2.serialize())
        self.assertEqual(v1.events, v2.events)
        self.assertEqual(v1.observe().pending, IDS[1])
        self.assertEqual(v1.advance(), v2.advance())
        self.assertEqual(v1.current_municipality().id, IDS[2])
        self.assertIsNone(v1.current_municipality().population)
        self.assertEqual(v1.save(), v2.save())
        self.assertEqual(load_save(v2.save(), self.baseline, self.scenario).observe(), v2.observe())

    def test_incompatible_or_corrupt_saves_are_rejected(self):
        save = replay(self.baseline, self.scenario, 42, COMMANDS).save()
        cities = self.data_dir / "cities.json"
        raw = cities.read_bytes()
        cities.write_bytes(raw.replace(b"728714", b"728715"))
        changed = ObservedBaseline.load(self.data_dir)
        self.assertEqual(self.baseline.municipality(IDS[1]).population, 728714)
        self.assertEqual(changed.municipality(IDS[1]).population, 728715)
        with self.assertRaisesRegex(SimulationError, "Incompatible observed baseline"):
            load_save(save, changed, self.scenario)
        with self.assertRaisesRegex(SimulationError, "Incompatible scenario"):
            load_save(save, self.baseline, replace(self.scenario, municipalities=IDS[:2]))

        for change, message in (
            ({"version": 3}, "Unsupported save version"),
            ({"version": True}, "Save version must be an integer"),
            ({"state_sha256": "0" * 64}, "Save state hash"),
            ({"commands": [{"type": "advance"}]}, "Replay command 0: Queue a review"),
            ({"commands": [{"type": "advance", "count": 2}]}, "Replay command 0: Expected fields"),
            ({"commands": {}}, "Save commands must be a list"),
        ):
            with self.subTest(change=change), self.assertRaisesRegex(SimulationError, message):
                load_save(canonical_bytes({**json.loads(save), **change}), self.baseline, self.scenario)

    def test_baseline_rejects_unknown_entity_references(self):
        cities = self.data_dir / "cities.json"
        cities.write_bytes(cities.read_bytes().replace(b"NO-0301", b"NO-9999"))
        with self.assertRaisesRegex(SimulationError, "municipality ID in cities.json"):
            ObservedBaseline.load(self.data_dir)

    def test_headless_reference_run_reads_shipped_data_and_preserves_its_bytes(self):
        data_dir = ROOT / "web" / "data"
        files = [data_dir / name for name in ("world.json", "cities.json", "munis.json")]
        before = [sha256(path.read_bytes()) for path in files]
        baseline = ObservedBaseline.load(data_dir)
        with self.assertRaises(TypeError):
            baseline.municipalities[IDS[0]] = baseline.municipality(IDS[1])
        with self.assertRaises(FrozenInstanceError):
            baseline.municipality(IDS[0]).population = 0
        with self.assertRaises(FrozenInstanceError):
            baseline.ref.sha256 = "changed"
        with self.assertRaises(FrozenInstanceError):
            Simulation(baseline, self.scenario, 42).observe().step = 2

        def run(hash_seed, *args):
            return subprocess.run([sys.executable, "-m", "pipeline.simulation", *args],
                                  cwd=ROOT, env={**os.environ, "PYTHONHASHSEED": str(hash_seed)},
                                  capture_output=True, check=True, timeout=30).stdout

        output = run(1, "demo")
        save = self.data_dir / "reference-save.json"
        save.write_bytes(run(2, "demo", "--save"))
        self.assertEqual(run(3, "replay", str(save)), output)
        self.assertEqual(run(4, "demo"), output)
        result = json.loads(output)
        self.assertEqual(result["state"]["step"], 3)
        self.assertEqual(len(result["events"]), 7)
        cities = {city["id"]: city for city in json.loads(files[1].read_bytes())}
        self.assertEqual(result["municipalities"], [
            {field: cities[identifier][field] for field in ("id", "cell", "population")} for identifier in IDS
        ])
        self.assertEqual([sha256(path.read_bytes()) for path in files], before)
