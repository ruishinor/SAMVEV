
import gzip
import hashlib
import json
import subprocess
import unittest
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"web/terrain/buildings/osm/herning"

class HerningBuildingTests(unittest.TestCase):
    def test_odbl_database_and_building_only_tiles(self):
        idx=json.loads((DATA/"index.json").read_text(encoding="utf-8"))
        self.assertEqual(idx["licence"],"ODbL 1.0")
        self.assertEqual(len(idx["tiles"]),16)
        for spec in (idx["input"],idx["sourceManifest"]):
            b=(DATA/"source"/spec["file"]).read_bytes()
            self.assertEqual(len(b),spec["bytes"])
            self.assertEqual(hashlib.sha256(b).hexdigest(),spec["sha256"])
        ids=set()
        for t in idx["tiles"]:
            raw=(DATA/t["path"]).read_bytes()
            self.assertEqual(len(raw),t["bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(),t["sha256"])
            with gzip.open(DATA/t["path"],"rb") as f:
                payload=f.read(16*1024*1024+1)
            self.assertLessEqual(len(payload),16*1024*1024)
            tile=json.loads(payload)
            self.assertEqual(tile["key"],t["key"])
            self.assertEqual(len(tile["features"]),t["features"])
            for f in tile["features"]:
                self.assertEqual(f["kind"],"building-area")
                self.assertEqual(f["geometry"]["type"],"Polygon")
                ids.add(f["id"])
        self.assertEqual(len(ids),27649)

    def test_browser_decoder(self):
        p=subprocess.run(["node","--test",str(Path(__file__).with_name("herning_buildings.mjs"))],capture_output=True,encoding="utf-8",timeout=60)
        self.assertEqual(p.returncode,0,p.stdout+p.stderr)
