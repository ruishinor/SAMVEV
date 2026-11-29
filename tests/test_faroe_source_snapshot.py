"""Offline validation of the retained Faroe pilot snapshot; no network or renderer."""
import gzip
import hashlib
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "data" / "prepared" / "faroe"

def load(p):
    return json.loads(p.read_bytes())

class FaroeSourceSnapshot(unittest.TestCase):
    def check_payload(self, folder, item):
        raw = (folder / item["file"]).read_bytes()
        self.assertEqual(len(raw), item["bytes"])
        self.assertEqual(hashlib.sha256(raw).hexdigest(), item["sha256"])
        return raw

    def test_sources(self):
        acquisition = load(ROOT / "acquisition.json")
        self.assertEqual(acquisition["blockers"], {})
        for layer, item in acquisition["layers"].items():
            with self.subTest(layer=layer):
                folder = ROOT / layer
                manifest = load(folder / "manifest.json")
                for k in ("bytes", "file", "sha256"):
                    self.assertEqual(item[k], manifest["payload"][k])
                raw = self.check_payload(folder, item)
                if layer != "elevation":
                    rows = json.loads(gzip.decompress(raw))["features"]
                    self.assertEqual(len(rows), manifest["sourceIds"])
                    self.assertEqual(len({r["id"] for r in rows}), len(rows))
        buildings = ROOT / "buildings"
        m = load(buildings / "manifest.json")
        rejects = json.loads(gzip.decompress(self.check_payload(buildings, m["rejectedPayload"])))
        self.assertEqual({x["objectId"] for x in rejects}, set(m["rejectedInvalidObjectIds"]))
        self.assertEqual(m["queryObjectIds"], m["sourceIds"] + len(m["excludedOutsideWgs84ObjectIds"]) + len(rejects))
        osm = ROOT / "osm"
        m = load(osm / "manifest.json")
        raw = gzip.decompress(self.check_payload(osm, m["payload"]))
        self.assertEqual(hashlib.sha256(raw).hexdigest(), m["sourceResponseSha256"])
        self.assertEqual(len(json.loads(raw)["elements"]), sum(m["counts"].values()))
        self.assertEqual(m["licence"], "ODbL 1.0")

    def test_compiled_tiles(self):
        report = load(ROOT / "compile.json")
        self.assertEqual(report["blockers"], {})
        for layer, result in report["layers"].items():
            with self.subTest(layer=layer):
                folder = ROOT / "laea" / layer
                source = ROOT / layer
                index = load(folder / "index.json")
                self.assertEqual(index["sourceManifestSha256"], hashlib.sha256((source / "manifest.json").read_bytes()).hexdigest())
                self.assertFalse(index["replacementCoverage"])
                self.assertEqual(index["tileSpanKm"], 3.84)
                keys, ids = set(), set()
                nbytes = fragments = 0
                for tile in index["tiles"]:
                    self.assertEqual(tile["key"], f"0-{tile['x']}-{tile['y']}")
                    self.assertNotIn(tile["key"], keys)
                    keys.add(tile["key"])
                    self.assertLess(tile["x"], 0)
                    self.assertEqual(tile["path"], f"tiles/{tile['key']}-{tile['sha256'][:12]}.json.gz")
                    raw = self.check_payload(folder, {**tile, "file":tile["path"]})
                    decoded = json.loads(gzip.decompress(raw))
                    self.assertEqual(decoded["key"], tile["key"])
                    self.assertEqual(len(decoded["features"]), tile["features"])
                    self.assertEqual(len({f["part"] for f in decoded["features"]}), tile["features"])
                    ids.update(f["id"] for f in decoded["features"])
                    nbytes += len(raw)
                    fragments += len(decoded["features"])
                source_rows = json.loads(gzip.decompress((source/"features.geojson.gz").read_bytes()))["features"]
                self.assertEqual(ids, {f["id"] for f in source_rows} - set(index["outsideProjectedClip"]))
                self.assertEqual(len(keys), result["tileCount"])
                self.assertEqual(len(ids), result["sourceParts"])
                self.assertEqual(nbytes, result["tileBytes"])
                self.assertEqual(fragments, result["tileFragments"])

if __name__ == "__main__":
    unittest.main()
