"""Run the shipped JS model, verify original fixtures, and compare Python/JS session bytes."""
import json
from pathlib import Path
import subprocess
import unittest

from pipeline.simulation.codec import SimulationError, canonical_bytes
from pipeline.simulation import transport

ROOT = Path(__file__).resolve().parents[1]
ASSETS = ROOT / "web/js/ext/simulation"


class TransportReferenceTests(unittest.TestCase):
    def test_reference_and_session(self):
        script = Path(__file__).with_name("s02_transport.mjs")
        result = subprocess.run(["node", str(script)], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Passed 224 reference assertions", result.stdout)

    def test_python_browser_contract(self):
        script = Path(__file__).with_name("s02_transport.mjs")
        result = subprocess.run(["node", str(script), "--json"], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        cases = json.loads(result.stdout)
        self.assertGreater(len(cases), 20)
        for case in cases:
            raw = (ASSETS / (case["scenario"] + ".json")).read_bytes()
            doc = case["document"]
            commands = doc["commands"]
            self.assertEqual(transport.replay(raw, commands), case["live"])
            self.assertEqual(transport.save(raw, commands), doc)
            self.assertEqual(transport.load(raw, canonical_bytes(doc)), case["live"])
            with self.assertRaises(SimulationError):
                transport.load(raw, canonical_bytes({**doc, "state_sha256": "0"*64}))

    def test_current_geographic_ids(self):
        cities = {c["id"] for c in json.loads((ROOT / "web/data/cities.json").read_text(encoding="utf-8"))}
        world = json.loads((ROOT / "web/data/world.json").read_text(encoding="utf-8"))
        self.assertEqual((world["grid"]["cols"], world["grid"]["rows"]), (173, 236))
        for path in sorted(ASSETS.glob("s02*.json")):
            scenario = json.loads(path.read_text(encoding="utf-8"))
            for node in scenario["nodes"]:
                self.assertIn(node["municipality_id"], cities, (path.name, node["id"]))
