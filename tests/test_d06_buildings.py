"""D06 verifies original W04 asset bytes and source geometry categories."""
import gzip
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "web/terrain/buildings/n50"

class BuildingAssets(unittest.TestCase):
    def test_preserved_w04_tiles(self):
        idx = json.loads((DATA / "index.json").read_text(encoding="utf-8"))
        self.assertEqual(len(idx["tiles"]), 48)
        counts = {}
        for t in idx["tiles"]:
            raw = (DATA / t["path"]).read_bytes()
            self.assertEqual(len(raw), t["bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(), t["sha256"])
            with gzip.open(DATA / t["path"], "rb") as f:
                payload = f.read(8*1024*1024+1)
            self.assertLessEqual(len(payload), 8*1024*1024)
            tile = json.loads(payload)
            self.assertEqual(tile["key"], t["key"])
            self.assertEqual(len(tile["features"]), t["features"])
            for feature in tile["features"]:
                kind = feature["kind"]
                if kind in ("building-area", "building-point", "roof-edge"):
                    counts.setdefault(kind,set()).add(feature["id"])
                    self.assertEqual(feature["geometry"]["type"], {"building-area":"Polygon","building-point":"Point","roof-edge":"LineString"}[kind])
        self.assertEqual({k:len(v) for k,v in counts.items()}, {"building-area":5384,"building-point":6711,"roof-edge":5500})
