"""Validate source compatibility without registering a new runtime packet."""
import json
import unittest
from shapely.geometry import shape, box
from tools.d10_faroe_candidate import build, ATTRIBUTION, TERMS, grade_separated

class FaroeCompatibilityTests(unittest.TestCase):
    def test_grade_separation_is_not_rendered_as_surface(self):
        self.assertFalse(grade_separated({"road_elevation_type": -1, "from_elevation_level": 0, "to_elevation_level": 0}))
        self.assertFalse(grade_separated({}))
        for field, values in (
            ("tunnel", (1,)),
            ("road_elevation_type", (1, 3, 5, 7)),
            ("from_elevation_level", (-2, -1, 1, 2)),
            ("to_elevation_level", (-2, -1, 1, 2)),
        ):
            for value in values:
                with self.subTest(field=field, value=value):
                    self.assertTrue(grade_separated({field: value}))

    def test_bounded_official_candidate(self):
        raw, report = build()
        packet = json.loads(raw)
        self.assertEqual(packet["status"],"staging-only")
        self.assertEqual(packet["attribution"],ATTRIBUTION)
        self.assertEqual(packet["license"],TERMS)
        self.assertEqual(report["old_water_feature_count"],23)
        self.assertEqual(report["geometry_clip_sources"], ["official-islands", "pilot-extent"])
        self.assertEqual(report["source_counts"],{"islands":13,"roads":7711,"buildings":22063})
        self.assertEqual(set(x["kind"] for x in packet["features"]),{"building-area","road-or-path"})
        self.assertTrue(all(shape(x["geometry"]).is_valid and box(*packet["bounds"]).buffer(1e-8).covers(shape(x["geometry"])) for x in packet["features"]))
        self.assertEqual(len(packet["features"]),sum(report["candidate_counts"].values()))
        self.assertTrue(all(set(x)=={"id","kind","geometry"} for x in packet["features"]))
        self.assertLessEqual(len(raw),2*1024*1024)
