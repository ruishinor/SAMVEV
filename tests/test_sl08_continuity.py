"""Fictional continuity adapter regression, using the existing Node test pattern."""
from pathlib import Path
import subprocess
import unittest

class SyntheticContinuityTests(unittest.TestCase):
    def test_fictional_continuity(self):
        result = subprocess.run(["node", str(Path(__file__).with_name("sl08_continuity.mjs"))], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
