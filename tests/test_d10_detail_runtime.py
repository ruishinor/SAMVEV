"""Offline verification of generated D10 detail packet inventory and geography."""
import hashlib
import json
import unittest
from pathlib import Path
from shapely.geometry import Point, shape, box
from PIL import Image
ROOT=Path(__file__).resolve().parents[1]/"web/data/territory-detail"


class TerritorialDetailTest(unittest.TestCase):
    def test_retained_runtime_inventory(self):
        idx=json.loads((ROOT/"index.json").read_text())
        self.assertEqual({r["entity_id"] for r in idx["overview"]},{"territory:GL","territory:FO","territory:NO-JM","territory:NO-SV"})
        self.assertEqual({r["id"] for r in idx["details"]},{"nuuk","klaksvik","torshavn","longyearbyen","jan-mayen"})
        def verify(desc):
            p=ROOT/desc["file"]
            raw=p.read_bytes()
            self.assertEqual(len(raw),desc["bytes"])
            self.assertEqual(hashlib.sha256(raw).hexdigest(),desc["sha256"])
            return p
        for r in idx["overview"]:
            with Image.open(verify(r["image"])) as im:
                self.assertEqual(im.mode,"RGBA")
                self.assertGreater(r["image"]["valid_painted_cells"],0)
        for r in idx["details"]:
            p=json.loads(verify(r["packet"]).read_text())
            self.assertEqual(p["bounds"],r["bounds"])
            self.assertEqual(len(p["features"]),r["features"])
            self.assertTrue(all(shape(f["geometry"]).is_valid for f in p["features"]))
            if r["id"]=="torshavn":
                self.assertEqual(r["place_id"],"ne-place:1159146943")
                self.assertEqual(len(p["features"]),23)
                self.assertEqual({f["kind"] for f in p["features"]},{"water-area","waterway-line"})
            if r["id"]=="jan-mayen":
                self.assertEqual(r["focus"]["name"],"Olonkinbyen")
                territory=json.loads((ROOT.parent/"territories/NO-JM.json").read_bytes())
                self.assertTrue(shape(territory["land"][0]["geometry"]).covers(Point(r["focus"]["xy"])))
            if r["id"] in {"nuuk","longyearbyen"}:
                m={k:shape(g) for k,g in p["masks"].items()}
                self.assertLess(m["sea"].intersection(m["coastal-land"]).area,1e-6)
                self.assertLess(m["mapped-inland-water"].difference(m["coastal-land"]).area,1e-6)
                self.assertAlmostEqual(m["sea"].area+m["coastal-land"].area,14.7456,places=4)
            if r["id"]=="nuuk":
                self.assertGreater(p["image"]["valid_painted_cells"],0)
                self.assertGreater(p["image"]["missing_or_disputed_cells"],0)
                self.assertEqual(p["image"]["style"],"shaded-relief")
                with Image.open(verify(p["image"])) as im:
                    self.assertEqual(im.size,(32,32))
                    self.assertEqual(im.mode,"RGBA")
