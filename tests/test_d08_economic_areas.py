import subprocess,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class EconomicAreas(unittest.TestCase):
    def test_source_assets(self):
        r=subprocess.run(["node","--test","tests/economic_areas.mjs"],cwd=ROOT,capture_output=True,text=True,timeout=90)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
