"""Validate D10 staging and compile territory-clipped environmental geometry.

Run from the repository root: python -m tools.d10_north_atlantic
Optional: --output PATH writes a reproducible staging result (not runtime data).
No acquisition or network access required; inputs are the pinned tracked subsets.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

from shapely.geometry import shape, mapping
from shapely.ops import transform
from shapely import make_valid
from pipeline.core.geo import Frame, NORDIC_LAEA

ROOT = Path(__file__).resolve().parents[1]
STAGING = ROOT / "data/prepared/d10"
EXPECTED = {"territory:NO-SV", "territory:NO-JM", "territory:GL", "territory:FO"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def polygon_parts(geom):
    if geom.is_empty:
        return []
    if geom.geom_type == "Polygon":
        return [geom]
    if geom.geom_type in ("MultiPolygon", "GeometryCollection"):
        return [p for g in geom.geoms for p in polygon_parts(g)]
    return []


def compile_staging():
    overview = read(STAGING / "north-atlantic-overview.json")
    candidates = read(STAGING / "north-atlantic-environment-candidates.json")
    world = read(ROOT / "web/data/world.json")
    p = overview["projection"]
    assert p["proj4"] == NORDIC_LAEA == world["projection"]["proj4"]
    assert p["x0_km"] == world["projection"]["x0_km"]
    assert p["y1_km"] == world["projection"]["y1_km"]
    for key in ("cols", "rows", "radius"):
        assert overview["legacy_grid"][key] == world["grid"][key]
    frame = Frame(p["x0_km"], p["y1_km"])
    def to_map(x, y, z=None):
        return frame.from_ll(x, y)

    entities = {e["id"]: e for e in overview["entities"]}
    assert len(entities) == len(overview["entities"]) == 7
    assert {f["entity_id"] for f in overview["land"]} == EXPECTED
    assert {e["id"] for e in entities.values() if e.get("source_code")} == EXPECTED
    assert all(entities[e]["affiliation"] == "NO" for e in ("territory:NO-SV", "territory:NO-JM"))
    assert all(entities[e]["affiliation"] == "DK" for e in ("territory:GL", "territory:FO"))
    assert all(e.get("antarctic_treaty_applies") for e in entities.values() if e["kind"] == "antarctic_claim_and_dependency")
    assert len({p["id"] for p in overview["places"]}) == len(overview["places"])
    for place in overview["places"]:
        assert place["entity_id"] in EXPECTED
        assert math.dist(frame.from_ll(place["lon"], place["lat"]), place["xy"]) < 0.001

    land = {}
    invalid_land = []
    for record in overview["land"]:
        geom = shape(record["geometry"])
        assert not geom.is_empty and geom.area > 0 and all(map(math.isfinite, geom.bounds))
        assert all(abs(a - b) < 1e-8 for a, b in zip(geom.bounds, record["bbox"]))
        if not geom.is_valid:
            invalid_land.append(record["entity_id"])
            # Repair only the working mask; preserve original source geometry in staging.
            geom = make_valid(geom)
        from shapely.ops import unary_union
        geom = unary_union(polygon_parts(geom))
        assert geom.is_valid and geom.area > 0
        land[record["entity_id"]] = geom

    compiled = []
    invalid_source = []
    for layer in candidates["layers"]:
        for record in layer["features"]:
            geom = transform(to_map, shape(record["geometry"]))
            if not geom.is_valid:
                invalid_source.append([layer["layer"], record["source_feature_index"]])
                geom = make_valid(geom)
            for eid, mask in land.items():
                parts = polygon_parts(geom.intersection(mask))
                if not parts:
                    continue
                from shapely.ops import unary_union
                clipped = unary_union(parts)
                assert clipped.is_valid and clipped.area > 0
                assert clipped.difference(mask).area < 1e-7
                compiled.append({
                    "entity_id": eid, "layer": layer["layer"],
                    "source_feature_index": record["source_feature_index"],
                    "source_id": record["source_id"],
                    "source_class": record["source_class"], "name": record["name"],
                    "geometry": mapping(clipped),
                })
    counts = {eid: {layer["layer"]: sum(f["entity_id"] == eid and f["layer"] == layer["layer"]
              for f in compiled) for layer in candidates["layers"]} for eid in sorted(EXPECTED)}
    return {
        "schema_version": 1, "status": "clipped_staging_only",
        "projection": p, "sources": [layer["source"] for layer in candidates["layers"]],
        "coverage": "Generalized source polygons clipped to target map units. Missing coverage is not absence.",
        "features": compiled, "validation": {"counts": counts, "invalid_land_masks_repaired": invalid_land,
            "invalid_source_polygons_repaired": invalid_source,
            "land_area_km2": {eid: round(mask.area, 2) for eid, mask in land.items()}},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = compile_staging()
    print(json.dumps(result["validation"], ensure_ascii=False, indent=2))
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
