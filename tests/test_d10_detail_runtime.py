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
            if r["id"]=="longyearbyen":
                from collections import Counter
                source=ROOT.parents[2]/"data/prepared/d10/acquired/longyearbyen-settlement"
                receipt=json.loads((source/"retention.json").read_text())
                self.assertEqual(receipt["source_counts"],{"building-area":653,"road-or-path":320})
                for item in receipt["files"]:
                    raw=(source/item["file"]).read_bytes()
                    self.assertEqual(len(raw),item["bytes"])
                    self.assertEqual(hashlib.sha256(raw).hexdigest(),item["sha256"])
                settlement=[f for f in p["features"] if f["kind"] in {"building-area","road-or-path"}]
                self.assertEqual(len(p["features"])-len(settlement),32)
                self.assertEqual(dict(Counter(f["kind"] for f in settlement)),receipt["runtime_counts"])
                self.assertEqual(p["settlement_source"]["runtime_counts"],receipt["runtime_counts"])
                self.assertEqual(r["packet"],receipt["packet"])
                dry=m["coastal-land"].difference(m["mapped-inland-water"]).buffer(1e-8)
                self.assertTrue(all(dry.covers(shape(f["geometry"])) for f in settlement))
                old={**p,"features":[f for f in p["features"] if f["kind"] not in {"building-area","road-or-path"}],"snapshots":p["snapshots"][:-1]}
                del old["settlement_source"]
                raw=(json.dumps(old,ensure_ascii=False,allow_nan=False,separators=(",",":"),sort_keys=True)+"\n").encode()
                self.assertEqual(hashlib.sha256(raw).hexdigest(),receipt["water_only_packet_sha256"])
            if r["id"]=="nuuk":
                self.assertGreater(p["image"]["valid_painted_cells"],0)
                self.assertGreater(p["image"]["missing_or_disputed_cells"],0)
                self.assertEqual(p["image"]["style"],"shaded-relief")
                with Image.open(verify(p["image"])) as im:
                    self.assertEqual(im.size,(32,32))
                    self.assertEqual(im.mode,"RGBA")
