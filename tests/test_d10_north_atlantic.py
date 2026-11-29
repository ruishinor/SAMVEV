"""Regression coverage for the D10 territory staging; no browser/runtime changes."""
import unittest

from tools.d10_north_atlantic import compile_staging


class NorthAtlanticStagingTest(unittest.TestCase):
    def test_existing_frame_and_clipped_geometry(self):
        result = compile_staging()
        validation = result["validation"]
        counts = validation["counts"]
        self.assertEqual(set(counts), {"territory:NO-SV", "territory:NO-JM", "territory:GL", "territory:FO"})
        self.assertGreater(counts["territory:GL"]["ice"], 0)
        self.assertGreater(counts["territory:NO-SV"]["ice"], 0)
        self.assertTrue(all(a > 0 for a in validation["land_area_km2"].values()))
        print("D10 staging:", validation)


if __name__ == "__main__":
    unittest.main()
