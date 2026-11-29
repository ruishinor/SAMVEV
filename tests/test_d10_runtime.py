import hashlib
import json
import unittest
from pathlib import Path
from shapely.geometry import shape
ROOT=Path(__file__).resolve().parents[1]
class TerritorialRuntime(unittest.TestCase):
    def test_runtime_packet(self):
        p=json.loads((ROOT/"web/data/north-atlantic.json").read_text())
        for name,sha in p["inputs"].items():
            self.assertEqual(hashlib.sha256((ROOT/"data/prepared/d10"/name).read_bytes()).hexdigest(),sha)
        world=json.loads((ROOT/"web/data/world.json").read_text())
        for k in ("proj4","x0_km","y1_km"): self.assertEqual(p["projection"][k],world["projection"][k])
        land={r["entity_id"]:shape(r["geometry"]) for r in p["land"]}
        self.assertEqual(set(land),{"territory:NO-SV","territory:NO-JM","territory:GL","territory:FO"})
        self.assertTrue(all(g.is_valid and g.area>0 for g in land.values()))
        self.assertEqual(len(p["places"]),25)
        self.assertEqual(len(p["population"]),26)
        self.assertEqual(len(p["environment"]),66)
        for r in p["environment"]:
            g=shape(r["geometry"])
            self.assertTrue(g.is_valid and g.difference(land[r["entity_id"]]).area<1e-7)
        src=json.loads((ROOT/"data/prepared/d10/north-atlantic-population.json").read_text())
        self.assertEqual(p["population"],src["observations"])
        self.assertEqual(p["population_sources"],src["sources"])
        self.assertEqual(p["unavailable"],src["unavailable"])
