"""Bounded terrain data and browser-independent mesh contracts."""
import subprocess
import unittest
import json
from pathlib import Path

import numpy as np
from tools.d04_water_agreement import require_water_agreement

from pipeline.terrain_pilot import check


class TerrainPilotTests(unittest.TestCase):
    def test_shipped_heights_shared_edges_and_nested_levels(self):
        result = check()
        self.assertEqual(result["tiles"], 432)
        self.assertEqual(result["sharedEdges"], 678)
        self.assertEqual(result["bytes"], 5_330_016)

    def test_loader_camera_and_mesh_contracts(self):
        result = subprocess.run(["node", "--test", str(Path(__file__).with_name("elevation_tiles.mjs"))],
                                capture_output=True, encoding="utf-8", timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_water_compiler_requires_matching_footprints(self):
        index = json.loads((Path(__file__).resolve().parents[1] / "web/terrain/water/index.json").read_text(encoding="utf-8"))
        for region in index["regions"]:
            self.assertEqual(region["recoveredWaterOutsideStaged"], 0)
            self.assertEqual(region["stagedWithoutRecoveredClass"], 0)
        known = np.array([[0, 1, 2], [3, 4, 5]], dtype=np.uint8)
        staged = np.array([[0, 0, 1], [1, 1, 1]], dtype=np.uint8)
        self.assertEqual(require_water_agreement("pilot", known, staged), (0, 0))
        changed = staged.copy()
        changed[0, 2] = 0
        with self.assertRaisesRegex(ValueError, "recoveredWaterOutsideStaged=1, stagedWithoutRecoveredClass=0"):
            require_water_agreement("pilot", known, changed)
        changed[0, 1] = 1
        with self.assertRaisesRegex(ValueError, "recoveredWaterOutsideStaged=1, stagedWithoutRecoveredClass=1"):
            require_water_agreement("pilot", known, changed)
        with self.assertRaisesRegex(ValueError, "shape mismatch"):
            require_water_agreement("pilot", known, staged[:1])
