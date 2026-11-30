import unittest
from pipeline.build import assert_population_build_allowed

class PopulationGuardTest(unittest.TestCase):
    def test_migrated_world_fails_closed(self):
        for names in ([],["world"],["regions"],["lenses"],["population","version"]):
            with self.subTest(names=names),self.assertRaises(ValueError):
                assert_population_build_allowed(names,{"population_spatial":{}})
    def test_legacy_and_explicit_refresh(self):
        assert_population_build_allowed([], {})
        assert_population_build_allowed(["population"], {"population_spatial":{}})
        assert_population_build_allowed(["version"], {"population_spatial":{}})
