"""Regression for the exact retained Nuuk source and its directed topology."""
import unittest
from tools.d10_coast_mask import compile_coast


class D10NuukCoastTest(unittest.TestCase):
    def test_partition(self):
        geo,manifest=compile_coast()
        v=manifest["validation"]
        self.assertEqual(v["coastline_features"],15)
        self.assertEqual(v["faces"],14)
        self.assertAlmostEqual(v["coastal_land_km2"]+v["sea_km2"],14.7456,places=5)
        self.assertLess(v["uncovered_m2"],1e-4)
        self.assertGreater(v["mapped_inland_water_km2"],0)
        self.assertEqual({f["properties"]["kind"] for f in geo["features"]},{"coastal-land","sea","mapped-inland-water"})


if __name__=="__main__":
    unittest.main()
