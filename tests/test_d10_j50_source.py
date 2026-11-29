"""Offline integrity check for retained authoritative Jan Mayen source and runtime."""
import hashlib
import json
import unittest
from pathlib import Path
from shapely.geometry import shape

ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/"data/prepared/d10/j50"

class J50Coastline(unittest.TestCase):
    def test_retained_source_and_runtime(self):
        m=json.loads((SOURCE/"manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(m["publisher"],"Norsk Polarinstitutt")
        self.assertEqual(m["license"],"CC BY 4.0")
        self.assertEqual(m["feature_count"],60)
        self.assertEqual(m["archive_sha256"],"c3e06833affc45d22a68aee32b19e32e3d3d482339bc03db29209816150e426d")
        self.assertEqual(set(m["files"]),{"J50_Land_f."+ext for ext in ("shp","shx","dbf","prj","cpg")}|{"_Lisens_License.txt"})
        for name,digest in m["files"].items():
            self.assertEqual(hashlib.sha256((SOURCE/name).read_bytes()).hexdigest(),digest,name)
        self.assertEqual((ROOT/m["license_path"]).read_bytes(),(SOURCE/"_Lisens_License.txt").read_bytes())
        land=json.loads((ROOT/"web/data/territories/NO-JM.json").read_text(encoding="utf-8"))["land"][0]
        self.assertEqual(land["source_publisher"],m["publisher"])
        self.assertEqual(land["source_license"],m["license"])
        g=shape(land["geometry"])
        self.assertTrue(g.is_valid)
        self.assertAlmostEqual(g.area,m["area_km2"],places=6)
        self.assertEqual(list(g.bounds),m["bbox"])
        old=shape(json.loads((SOURCE/"legacy-natural-earth-jan-mayen.json").read_text(encoding="utf-8"))["geometry"])
        self.assertAlmostEqual(old.area,m["prior_area_km2"],places=6)
        self.assertAlmostEqual(old.symmetric_difference(g).area,m["symmetric_difference_km2"],places=6)
        self.assertAlmostEqual(g.area,375.52419319654354,places=6)
