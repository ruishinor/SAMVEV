"""Check that each curated outline belongs to one shipped site and stays in its published region."""
import json
import unittest
from pathlib import Path

from shapely.geometry import shape


DATA = Path(__file__).resolve().parents[1] / "web" / "data"


def data(name):
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


class SiteDetailsTests(unittest.TestCase):
    def test_site_links_and_geometry(self):
        resources = data("resources")["items"]
        infrastructure = data("infrastructure")
        records = {"resource": resources, "port": infrastructure["ports"], "airport": infrastructure["airports"],
                   "wonder": data("wonders")["wonders"]}
        details = data("site_details")
        osm = data("site_osm_geometry")["geometries"]
        source_ids = set()
        site_keys = set()
        inventory_links = set()
        for site in details["sites"]:
            with self.subTest(site=site["key"]):
                self.assertNotIn(site["key"], site_keys)
                site_keys.add(site["key"])
                matches = [i for i, row in enumerate(records[site["kind"]])
                           if all(row.get(k) == v for k, v in site["match"].items())]
                self.assertEqual(len(matches), 1)
                link = (site["kind"], matches[0])
                self.assertNotIn(link, inventory_links)
                inventory_links.add(link)
                entry = site["map"]
                self.assertIn(entry["source"], details["sources"])
                self.assertTrue(entry["sourceIds"])
                for source_id in entry["sourceIds"]:
                    key = (entry["source"], source_id)
                    self.assertNotIn(key, source_ids)
                    source_ids.add(key)
                geometry = shape(osm[site["key"]] if entry["source"] == "osm" else entry["geometry"])
                self.assertTrue(geometry.is_valid and not geometry.is_empty)
                x0, y0, x1, y1 = geometry.bounds
                self.assertTrue(3 < x0 <= x1 < 33 and 54 < y0 <= y1 < 72, geometry.bounds)
        self.assertEqual(set(osm), {s["key"] for s in details["sites"] if s["map"]["source"] == "osm"})

    def test_named_airport_thresholds_castle_courtyard_and_mine_surface(self):
        details = {site["key"]: site for site in data("site_details")["sites"]}
        for key, icao, runway_count, threshold in [
            ("gardermoen", "ENGM", 2, [11.073699951171875, 60.185001373291016]),
            ("arlanda", "ESSA", 3, [17.91320037841797, 59.637298583984375]),
            ("kastrup", "EKCH", 3, [12.603536, 55.592201]),
        ]:
            with self.subTest(airport=icao):
                self.assertEqual(details[key]["match"]["id"], icao)
                lines = details[key]["map"]["geometry"]["coordinates"]
                self.assertEqual(len(lines), runway_count)
                self.assertTrue(all(len(line) == 2 for line in lines))
                self.assertEqual(lines[0][0], threshold)
        osm = data("site_osm_geometry")["geometries"]
        self.assertEqual(len(shape(osm["kronborg"]).interiors), 1)
        self.assertEqual(osm["kirunavaara"]["type"], "MultiLineString")
        self.assertEqual(len(osm["kirunavaara"]["coordinates"]), 3)
