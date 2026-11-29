"""Bounded passenger allocation and backlog regression checks."""
from pathlib import Path
import subprocess
import unittest


class PassengerTests(unittest.TestCase):
    def test_passenger_conservation(self):
        script = Path(__file__).with_name("sl04_passenger.mjs")
        result = subprocess.run(["node", str(script)], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_crosswalk_airport_anchor_projection(self):
        import json
        from pyproj import CRS, Transformer
        root = Path(__file__).resolve().parents[1]
        receipt = json.loads((root / "docs/sl04/OSLO_STOCKHOLM_SOURCES.json").read_text(encoding="utf-8"))
        check = receipt["crosswalk"]["airport_anchor_check"]
        infra = json.loads((root / "web/data/infrastructure.json").read_text(encoding="utf-8"))
        airports = {a["id"]: a for a in infra["airports"]}
        tr = Transformer.from_crs(4326, CRS.from_proj4(check["projection"]), always_xy=True)
        x0, y1 = check["frame_origin_km"]
        crosswalk = (root / "web/js/ext/simulation/passenger-crosswalk.mjs").read_text(encoding="utf-8")
        for row in check["records"]:
            a = airports[row["id"]]
            self.assertEqual(row["map_km"], [a["x"], a["y"]])
            lon, lat = row["lon_lat"]
            x, y = tr.transform(lon, lat)
            self.assertLess(((x-x0-a["x"])**2+(y1-y-a["y"])**2)**0.5, 0.1)
            self.assertIn(f"x:{lon:.3f},y:{lat:.3f}", crosswalk)
