import json
import unittest
from pathlib import Path
from pyproj import Transformer
ROOT=Path(__file__).resolve().parents[1]

class ExtendedGeography(unittest.TestCase):
    def test_packet_frame_and_raster(self):
        w=json.loads((ROOT/"web/data/world.json").read_text())
        t=json.loads((ROOT/"web/data/north-atlantic.json").read_text())
        p=json.loads((ROOT/"web/data/extended-geography.json").read_text())
        self.assertEqual(p["schema_version"],1)
        self.assertEqual(p["projection"],{k:w["projection"][k] for k in ("proj4","x0_km","y1_km")})
        self.assertEqual(p["legacy_bounds"],[0,0,w["width"],w["height"]])
        s=p["water"];a,b,c,d=s["bounds"]
        for x0,y0,x1,y1 in [p["legacy_bounds"],*t["bounds"].values()]:
            self.assertLessEqual(a,x0);self.assertLessEqual(b,y0)
            self.assertGreaterEqual(c,x1);self.assertGreaterEqual(d,y1)
        self.assertEqual(s["width"]*s["step_km"],c-a)
        self.assertEqual(s["height"]*s["step_km"],d-b)
        self.assertLessEqual(s["width"]*s["height"],2000000)
        counts=[0]*5
        self.assertEqual(len(s["rows"]),s["height"])
        for row in s["rows"]:
            self.assertEqual(len(row)%2,0)
            self.assertEqual(sum(row[::2]),s["width"])
            for n,v in zip(row[::2],row[1::2]):
                self.assertGreater(n,0);self.assertIn(v,range(5));counts[v]+=n
        self.assertEqual(counts,s["counts"])
        self.assertTrue(all(n>0 for n in counts))
        self.assertEqual(len(p["sources"]),6)
        self.assertTrue(any(r.get("relief_gap") for r in p["context"]["polygons"]))
        self.assertEqual({r["id"] for r in p["outline"]},set(t["coverage"]))
        self.assertGreater(len(p["context"]["polygons"]),100)
        self.assertLess((ROOT/"web/data/extended-geography.json").stat().st_size,800000)
    def test_named_locations_independent_projection(self):
        p=json.loads((ROOT/"web/data/north-atlantic.json").read_text())
        tr=Transformer.from_crs("EPSG:4326",p["projection"]["proj4"],always_xy=True)
        for r in p["place_index"]:
            x,y=tr.transform(r["lon"],r["lat"])
            self.assertAlmostEqual(x-p["projection"]["x0_km"],r["xy"][0],delta=.001)
            self.assertAlmostEqual(p["projection"]["y1_km"]-y,r["xy"][1],delta=.001)
