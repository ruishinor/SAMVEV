import io
import unittest
from pipeline.sources.census_population import parse_rows, SOURCE_ID
from pipeline.sources import registry

class CensusPopulationTest(unittest.TestCase):
    def test_tags_codes_and_unallocated(self):
        stream=io.StringIO("GRD_ID,T,CNTR_ID\nCRS3035RES1000mN4000000E4000000,8,NO;FI\nCRS3035RES1000mN4001000E4000000,-8888,NO\nNO_unallocated,10,NO\nCRS3035RES1000mN4002000E4000000,-9999,SE\n")
        # comma-separated rows; use a space-delimited country tag to keep CSV dialect unambiguous
        stream=io.StringIO(stream.getvalue().replace("NO;FI","NO FI"))
        arr, rec=parse_rows(stream)
        self.assertEqual(arr["population_raw"].tolist(),[8,-8888,-9999])
        self.assertEqual(arr["reporting_countries"].tolist(),["FI,NO","NO","SE"])
        self.assertEqual(rec["unallocated_totals"],{"NO_unallocated":"10"})
    def test_reject_duplicate(self):
        row="CRS3035RES1000mN4000000E4000000,8,NO\n"
        with self.assertRaises(ValueError):
            parse_rows(io.StringIO("GRD_ID,T,CNTR_ID\n"+row+row))
    def test_explicit_intake_only(self):
        self.assertNotIn(SOURCE_ID,registry())
        self.assertIn(SOURCE_ID,registry(include_optional=True))
