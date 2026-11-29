import hashlib
import json
import unittest
from pathlib import Path
from shapely.geometry import shape
from shapely import prepare
ROOT=Path(__file__).resolve().parents[1]
class TerritorialRuntime(unittest.TestCase):
    def test_runtime_packet(self):
        from tools.d10_runtime import build,split_packets
        expected=split_packets(build())
        for path,content in expected.items():
            # Shapely mapping returns coordinate tuples; JSON packets contain lists.
            # Compare JSON-domain values without constructing a huge unittest diff.
            actual=json.loads(path.read_text(encoding="utf-8"))
            expected_json=json.loads(json.dumps(content,allow_nan=False))
            self.assertTrue(actual==expected_json,f"Generated runtime packet differs: {path}")
        p=json.loads((ROOT/"web/data/north-atlantic.json").read_text(encoding="utf-8"))
        bounds=p["bounds"]
        place_index=p["place_index"]
        for key in ("land","places","environment","population","unavailable"):
            p[key]=[]
        for entity_id in p["coverage"]:
            part=json.loads((ROOT/"web/data/territories"/(entity_id.split(":")[1]+".json")).read_text(encoding="utf-8"))
            self.assertEqual(part["entity_id"],entity_id)
            for key in ("land","places","environment","population","unavailable"):
                self.assertTrue(all(r["entity_id"]==entity_id for r in part[key]))
                p[key].extend(part[key])
        for name,sha in p["inputs"].items():
            self.assertEqual(hashlib.sha256((ROOT/"data/prepared/d10"/name).read_bytes()).hexdigest(),sha)
        world=json.loads((ROOT/"web/data/world.json").read_text())
        for k in ("proj4","x0_km","y1_km"): self.assertEqual(p["projection"][k],world["projection"][k])
        land={r["entity_id"]:shape(r["geometry"]) for r in p["land"]}
        self.assertEqual(set(land),{"territory:NO-SV","territory:NO-JM","territory:GL","territory:FO"})
        self.assertTrue(all(g.is_valid and g.area>0 for g in land.values()))
        self.assertEqual(bounds,{r["entity_id"]:r["bbox"] for r in p["land"]})
        self.assertEqual(place_index,p["places"])
        self.assertEqual(len(p["places"]),25)
        self.assertEqual(len(p["population"]),26)
        self.assertEqual(len(p["environment"]),314)
        for mask in land.values(): prepare(mask)
        for r in p["environment"]:
            g=shape(r["geometry"])
            mask=land[r["entity_id"]]
            self.assertTrue(g.is_valid and (mask.covers(g) or g.difference(mask).area<1e-7))
        src=json.loads((ROOT/"data/prepared/d10/north-atlantic-population.json").read_text())
        self.assertCountEqual([json.dumps(r,sort_keys=True) for r in p["population"]],[json.dumps(r,sort_keys=True) for r in src["observations"]])
        self.assertEqual(p["population_sources"],src["sources"])
        self.assertEqual(p["unavailable"],src["unavailable"])
