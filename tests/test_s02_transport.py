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

    def test_experimental_model(self):
        result = subprocess.run(["node", str(Path(__file__).with_name("s04_s08_experiments.mjs"))], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_current_infrastructure_links(self):
        infrastructure = json.loads((ROOT / "web/data/infrastructure.json").read_text(encoding="utf-8"))
        transport_data = json.loads((ROOT / "web/data/transport.json").read_text(encoding="utf-8"))
        ports = {n["id"]: n for n in infrastructure["ports"]}
        airports = {n["id"]: n for n in infrastructure["airports"]}
        flows = {f["id"]: f for f in transport_data["flows"]}
        for path in sorted(ASSETS.glob("s02*.json")):
            s = json.loads(path.read_text(encoding="utf-8"))
            sources = {x["id"] for x in s["provenance"].get("sources", [])}
            for n in s["nodes"]:
                if n["kind"] == "port":
                    current = ports[n["id"].split(":", 1)[1]]
                    self.assertEqual(transport_data["nodes"][n["id"]]["city"], n["municipality_id"])
                elif n["kind"] in ("airport", "airport_transfer_state"):
                    current = airports[n["source_entity"]["id"]]
                else:
                    self.assertIn(n["coordinate_source"], sources)
                    continue
                self.assertEqual((current["x"], current["y"], current["county"]), (n["x"], n["y"], n["municipality_id"]))
            for e in s["edges"]:
                if "source_flow_id" in e:
                    flow = flows[e["source_flow_id"]]
                    self.assertEqual({flow["origin"], flow["destination"]}, {e["from"], e["to"]})
                for source in e.get("source_ids", []):
                    self.assertIn(source, sources)

    def test_additional_service_networks(self):
        result = subprocess.run(["node", str(Path(__file__).with_name("s04_network_expansion.mjs"))], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        cities = {c["id"] for c in json.loads((ROOT / "web/data/cities.json").read_text(encoding="utf-8"))}
        data = json.loads((ROOT / "web/data/transport.json").read_text(encoding="utf-8"))
        flows = {f["id"]: f for f in data["flows"]}
        ports = {p["id"]: p for p in json.loads((ROOT / "web/data/infrastructure.json").read_text(encoding="utf-8"))["ports"]}
        paths = sorted(ASSETS.glob("s04-*.json"))
        self.assertEqual(len(paths), 3)
        for path in paths:
            raw = path.read_bytes()
            s = json.loads(raw)
            for n in s["nodes"]:
                self.assertIn(n["municipality_id"], cities)
                self.assertEqual(data["nodes"][n["id"]]["city"], n["municipality_id"])
                if "coordinate_source" not in n:
                    p = ports[n["id"].split(":", 1)[1]]
                    self.assertEqual((p["x"], p["y"]), (n["x"], n["y"]))
                else:
                    self.assertTrue(s["geography"]["coordinate_system"].startswith("EPSG:4326"))
                    self.assertIn(n["coordinate_source"], {x["id"] for x in s["provenance"]["sources"]})
            for e in s["edges"]:
                f = flows[e["source_flow_id"]]
                self.assertEqual({f["origin"], f["destination"]}, {e["from"], e["to"]})
                self.assertEqual(f["table"], e["source_table"])
                self.assertEqual(f["category"], "ferry")
            commands = [{"type":"close"}, {"type":"limited_service"}, {"type":"restore"}]
            self.assertEqual(transport.load(raw, canonical_bytes(transport.save(raw, commands))), transport.replay(raw, commands))

    def test_network_and_shared_capacity(self):
        result = subprocess.run(["node", str(Path(__file__).with_name("s05_s06_network.mjs"))], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_simulation_extension_module_syntax(self):
        for path in sorted(ASSETS.glob("*.js")) + sorted(ASSETS.glob("*.mjs")):
            result = subprocess.run(["node", "--input-type=module", "--check"], input=path.read_text(encoding="utf-8"), capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, path.name + ": " + result.stderr)

    def test_timed_experiments_and_reference_context(self):
        result = subprocess.run(["node", str(Path(__file__).with_name("s07_s08_timed.mjs"))], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        context = json.loads((ASSETS / "reference-context.json").read_text(encoding="utf-8"))
        data = json.loads((ROOT / context["source_path"]).read_text(encoding="utf-8"))
        flows = {f["id"]: f for f in data["flows"]}
        self.assertEqual(len(context["observations"]), 6)
        for row in context["observations"]:
            for k in ("passenger", "freight"):
                self.assertEqual(row[k], flows[row[k]["id"]])
            self.assertEqual(row["source"], data["tables"][row["passenger"]["table"]])
            self.assertEqual(row["passenger"]["origin"], row["freight"]["origin"])
            self.assertEqual(row["passenger"]["destination"], row["freight"]["destination"])
        for x in context["comparisons"]:
            scenario = json.loads((ASSETS / (x["scenario"] + ".json")).read_text(encoding="utf-8"))
            source = next(s for s in scenario["provenance"]["sources"] if s["id"] == x["source_id"])
            self.assertEqual(source["url"], x["source_url"])
