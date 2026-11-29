"""Check shipped D07 assets and exercise the browser-independent decoder on actual data."""
import gzip,hashlib,json,subprocess,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
class TransportDetail(unittest.TestCase):
    def test_original_tiles_and_counts(self):
        for provider,pilot,count in (("n50","oslo-lillestrom",48),("osm","herning",16)):
            root=ROOT/"web/terrain/transport"/provider
            staged=ROOT/"data/prepared/d07"/provider/pilot
            idx=json.loads((root/"index.json").read_text())
            self.assertEqual(len(idx["tiles"]),count)
            self.assertFalse(idx["replacementCoverage"])
            for t in idx["tiles"]:
                b=(root/t["path"]).read_bytes()
                self.assertEqual(b,(staged/t["path"].replace(".bin",".json.gz")).read_bytes())
                self.assertEqual(hashlib.sha256(b).hexdigest(),t["sha256"])
                with gzip.open(root/t["path"],"rb") as stream:
                    raw=stream.read(32*1024*1024+1)
                self.assertLessEqual(len(raw),32*1024*1024)
                self.assertEqual(len(json.loads(raw)["features"]),t["features"])
        for provider,pilot,count in (("nvdb-oslo","oslo-lillestrom",48),("nvdb-aurland","aurland",16)):
            root=ROOT/"web/terrain/transport"/provider
            idx=json.loads((root/"index.json").read_text())
            self.assertEqual(len(idx["tiles"]),count)
            self.assertFalse(idx["replacementCoverage"])
            self.assertEqual(idx["licence"],"NLOD 1.0")
            for t in idx["tiles"]:
                b=(root/t["path"]).read_bytes()
                self.assertEqual(hashlib.sha256(b).hexdigest(),t["sha256"])
        r=subprocess.run(["node","--test",str(ROOT/"tests/transport_detail.mjs")],cwd=ROOT,capture_output=True,text=True,timeout=90)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
