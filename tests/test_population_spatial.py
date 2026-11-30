import unittest
from copy import deepcopy
from pipeline.core.population_spatial import validate_population_spatial

class PopulationSpatialTest(unittest.TestCase):
    def setUp(self):
        self.cities=[{"id":"NO-0001","population":10,"pop_series":{"2016":None}},{"id":"SE-0001","population":5,"pop_series":{"2016":4}}]
        self.sources=[{"id":"census_population_2021","license":"CC BY 4.0","file_count":1}]
        self.world={"owner":[0,-1,1],"county":[0,-1,1],"counties":[{"geoid":"NO-0001"},{"geoid":"SE-0001"}],"pop":[7,0,5],"pop_2016":[0,0,4],"population_spatial":{"schema":1,"weight_year":2021,"source":"census_population_2021","historical_missing_municipalities":1,"records":[{"id":"NO-0001","year":2026,"hex":1,"population":3,"reason":"unowned_hex"}],"municipal_allocations":[{"id":"NO-0001","years":{"2016":None,"2026":{"published":10,"allocated_on_owned_hexes":7,"spatial_remainder":3}}},{"id":"SE-0001","years":{"2016":{"published":4,"allocated_on_owned_hexes":4,"spatial_remainder":0},"2026":{"published":5,"allocated_on_owned_hexes":5,"spatial_remainder":0}}}]}}
    def check(self):
        return validate_population_spatial(self.world,self.cities,self.sources)
    def test_legacy_and_valid(self):
        self.assertEqual(self.check(),[])
        del self.world["population_spatial"]
        self.assertEqual(self.check(),[])
    def test_reject_duplicate_or_relocated(self):
        row=self.world["population_spatial"]["records"][0]
        self.world["population_spatial"]["records"].append(deepcopy(row))
        self.assertTrue(self.check())
        self.world["population_spatial"]["records"].pop()
        row["hex"]=0
        self.assertTrue(self.check())
    def test_reject_missing_source_and_unconserved(self):
        self.assertTrue(validate_population_spatial(self.world,self.cities,[]))
        self.world["pop"][0]=10
        self.assertTrue(self.check())
