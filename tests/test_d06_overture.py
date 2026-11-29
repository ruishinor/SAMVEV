import json,hashlib,subprocess,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class OvertureAssets(unittest.TestCase):
    def test_assets(self):
        for pilot,count in (("aurland",16),("oslo-lillestrom",48)):
            root=ROOT/"web/terrain/buildings/overture"/pilot
            idx=json.loads((root/"index.json").read_text())
            self.assertEqual(idx["licence"],"ODbL 1.0")
            self.assertEqual(len(idx["tiles"]),count)
            self.assertEqual(hashlib.sha256((root/"source.json").read_bytes()).hexdigest(),idx["sourceManifest"]["sha256"])
            for t in idx["tiles"]:
                b=(root/t["path"]).read_bytes()
                self.assertEqual(len(b),t["bytes"])
                self.assertEqual(hashlib.sha256(b).hexdigest(),t["sha256"])
        p=subprocess.run(["node","--test","tests/overture_buildings.mjs"],cwd=ROOT,capture_output=True,text=True,timeout=180)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
