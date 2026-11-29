"""Validate committed W02 assets offline; never acquire or alter source geometry."""
import gzip
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.enums import MergeAlg
from shapely.geometry import box, shape
from shapely.ops import transform

from d05_landcover import CRS, ROOT, REGIONS, bounds, digest, grid, save_json
from w02_n50_features import OUT, SOURCE, PILOTS, reports

MEDIUM = {"B": "enclosed", "L": "elevated", "T": "ground", "U": "underground"}
TYPEVEG = {"annet", "barmarksløype", "bilferje", "enkelBilveg", "gangOgSykkelveg",
           "gangveg", "kanalisertVeg", "passasjerferje", "rampe", "rundkjøring", "sti", "traktorveg"}

def load(path):
    return json.loads(path.read_text(encoding="utf-8"))

def read(path, spec):
    if digest(path) != spec["sha256"] or path.stat().st_size != spec["bytes"]:
        raise ValueError("Asset checksum or size mismatch: " + str(path))
    with gzip.open(path, "rt", encoding="utf-8") as stream:
        return json.load(stream)["features"]

def validate():
    source = load(OUT / "sources.json")
    original = reports()
    expected = {s["file"]: s for report, _ in original.values() for s in report["inputs"]}
    actual = {s["file"]: s for s in source["archives"]}
    if len(source["archives"]) != 15 or set(actual) != set(expected):
        raise ValueError("Archive set changed")
    for key, spec in expected.items():
        if any(actual[key][k] != spec[k] for k in ("sha256", "bytes", "municipality", "orderDate")) or not actual[key]["hashVerified"]:
            raise ValueError("Archive provenance mismatch: " + key)
    if source["originalReportHashes"] != {p: h for p, (_, h) in original.items()}:
        raise ValueError("Source report hashes differ")
    result = {}
    project = Transformer.from_crs("EPSG:4326", CRS, always_xy=True).transform
    for pilot in PILOTS:
        directory = OUT / pilot
        manifest = load(directory / "coverage.json")
        region = REGIONS[pilot]
        extent = box(*bounds(region))
        buffered = extent.buffer(0.05)
        if manifest["boundsMapKm"] != region["bounds"] or manifest["projection"] != CRS or manifest["outputs"] != source["outputs"][pilot]:
            raise ValueError("Pilot manifest mismatch")
        allowed = {s["file"] for s in original[pilot][0]["inputs"]}
        inventories = {(s["archive"], s["layer"]): s for s in manifest["layers"]}
        ids, outputs, land, foreshore = set(), [], [], []
        transport = defaultdict(Counter)
        for spec in manifest["outputs"]:
            features = read(directory / spec["file"], spec)
            counts = Counter()
            duplicate = Counter()
            seen = {}
            for f in features:
                p = f["properties"]
                g = shape(f["geometry"])
                if f["id"] in ids or p["sourceArchive"] not in allowed:
                    raise ValueError("Duplicate ID or wrong archive")
                ids.add(f["id"])
                layer = inventories[(p["sourceArchive"], p["sourceLayer"])]
                cls = p["sourceClass"]
                if p["sourceProperties"][layer["classField"]] != cls:
                    raise ValueError("Source class mismatch")
                if g.geom_type != spec["geometry"] or g.is_empty or not g.is_valid:
                    raise ValueError("Invalid geometry")
                projected = transform(project, g)
                if not buffered.covers(projected):
                    raise ValueError("Geometry outside pilot")
                counts[cls] += 1
                key = (cls, g.normalize().wkb)
                if key in seen:
                    duplicate["sameArchive" if seen[key] == p["sourceArchive"] else "crossArchive"] += 1
                else:
                    seen[key] = p["sourceArchive"]
                if spec["theme"] == "land-cover" and spec["geometry"] == "Polygon":
                    (foreshore if cls == "FerskvannTørrfall" else land).append(projected)
                if spec["theme"] == "transport" and spec["geometry"] == "LineString":
                    raw = p["sourceProperties"]
                    for attr in ("medium", "typeveg", "vegkategori", "vegfase", "banestatus", "anleggstype"):
                        transport[cls + ":" + attr][str(raw.get(attr))] += 1
            if len(features) != spec["features"] or dict(counts) != spec["classes"] or spec["invalid"] != 0:
                raise ValueError("Feature count or class mismatch")
            outputs.append(dict(file=spec["file"], features=len(features), bytes=spec["bytes"],
                                sha256=spec["sha256"], exactDuplicateGeometryParts=dict(duplicate)))
        affine, dims = grid(region, 10)
        def mask(geoms, overlap=False):
            if not geoms:
                return np.zeros(dims, dtype="uint16")
            return rasterize(geoms, out_shape=dims, transform=affine, dtype="uint16",
                             merge_alg=MergeAlg.add if overlap else MergeAlg.replace)
        d04 = SOURCE / pilot
        water_spec = load(d04 / "finalization.json")["layers"]["water-area"]
        water = mask([transform(project, shape(f["geometry"])) for f in read(d04 / water_spec["file"], water_spec)]) > 0
        land_count = mask(land, True)
        dry = land_count > 0
        exposed = mask(foreshore) > 0
        def n(a):
            return int(np.count_nonzero(a))
        result[pilot] = dict(outputs=outputs, totalFeatures=len(ids), totalBytes=sum(s["bytes"] for s in outputs),
            transportAttributeCounts={k: dict(v) for k,v in sorted(transport.items())},
            coverage10m=dict(total=int(np.prod(dims)), landPolygon=n(dry), waterPolygon=n(water),
                exposedFreshwaterBed=n(exposed), overlappingLandPolygon=n(land_count > 1),
                landWaterOverlap=n(dry & water), neitherLandNorWater=n(~(dry | water)),
                neitherIncludingExposedBed=n(~(dry | water | exposed))),
            note="10 m pixel-centre sampling of committed polygons, not a claim of transport or building completeness")
    return dict(source="Kartverket N50 Kartdata", originalArchiveCount=len(expected),
                originalArchiveBytes=sum(s["bytes"] for s in expected.values()),
                mediumCodes=MEDIUM, typeVegCodes=sorted(TYPEVEG), pilots=result)

if __name__ == "__main__":
    result = validate()
    save_json(OUT / "offline-validation.json", result)
    print(json.dumps(result, ensure_ascii=False))
