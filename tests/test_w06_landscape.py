"""Validate the compiled landscape tiles and browser-independent drawing contract."""
import subprocess
import unittest
from pathlib import Path

class LandscapeTiles(unittest.TestCase):
    def test_landscape_contract(self):
        result=subprocess.run(["node","--test",str(Path(__file__).with_name("landscape_tiles.mjs"))],
            capture_output=True,encoding="utf-8",timeout=90)
        self.assertEqual(result.returncode,0,result.stdout+result.stderr)
