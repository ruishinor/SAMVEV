"""Acquire and clip Natural Earth 1:10m glaciated areas and lakes.

Run: python -m tools.d10_environment_10m --output tests/results/d10-environment-10m.json
Uses the staged territorial land masks, not surveyed shorelines. No runtime changes.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path
from urllib.request import urlopen

from shapely import make_valid
from shapely.geometry import Polygon, mapping, shape
from shapely.ops import transform, unary_union

from pipeline.core.geo import Frame, NORDIC_LAEA
from tools.d10_north_atlantic import ROOT, polygon_parts

SOURCE_COMMIT = "f1890d9f152c896d250a77557a5751a93d494776"
MAX_BYTES = 12 * 1024 * 1024
LAYERS = {
    "ice": ("ne_10m_glaciated_areas.geojson", "f3c5f88d9e24c0bfde61e9ca6eb797d351079a55"),
    "inland_water": ("ne_10m_lakes.geojson", "e48ec603e0943b62f8c81960fb990bb6bab4a4a8"),
}
# Conservative geographic prefilter only; actual membership is determined by clipping.
WINDOWS = {
    "territory:GL": (-76, 58, -10, 85),
    "territory:NO-SV": (8, 73, 38, 83),
    "territory:NO-JM": (-11, 69, -6, 73),
    "territory:FO": (-9, 60, -5, 64),
}


def intersects(a, b):
    return a[0] <= b[2] and a[2] >= b[0] and a[1] <= b[3] and a[3] >= b[1]


def acquire(filename, expected_blob):
    url = f"https://raw.githubusercontent.com/nvkelso/natural-earth-vector/{SOURCE_COMMIT}/geojson/{filename}"
    with urlopen(url, timeout=60) as response:
        raw = response.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError(f"Source exceeds byte limit: {filename}")
    blob = hashlib.sha1(f"blob {len(raw)}\0".encode() + raw).hexdigest()
    if blob != expected_blob:
        raise ValueError(f"Git blob mismatch: {filename}: {blob}")
    source = json.loads(raw)
    if source.get("type") != "FeatureCollection":
        raise ValueError(f"Unexpected source format: {filename}")
    return source["features"], {
        "publisher": "Natural Earth", "version": "v5.1.2",
        "scale": "1:10,000,000", "commit": SOURCE_COMMIT,
        "git_blob_sha1": blob, "sha256": hashlib.sha256(raw).hexdigest(),
        "bytes": len(raw), "url": url, "license": "Public domain",
        "license_url": "https://www.naturalearthdata.com/about/terms-of-use/",
    }


def compile_environment():
    overview = json.loads((ROOT / "data/prepared/d10/north-atlantic-overview.json").read_text(encoding="utf-8"))
    projection = overview["projection"]
    if projection["proj4"] != NORDIC_LAEA:
        raise ValueError("Unexpected projection")
    frame = Frame(projection["x0_km"], projection["y1_km"])
    masks = {record["entity_id"]: unary_union(polygon_parts(make_valid(shape(record["geometry"]))))
             for record in overview["land"]}
    if set(masks) != set(WINDOWS) or any(not m.is_valid or m.is_empty or m.area <= 0 for m in masks.values()):
        raise ValueError("Invalid territory masks")

    # Inland water can occupy holes in the mapped land mask. Include enclosed
    # holes, but never extend a lake beyond the territory exterior.
    water_masks = {eid: unary_union([Polygon(p.exterior) for p in polygon_parts(mask)])
                   for eid, mask in masks.items()}
    candidates = {eid: {layer: 0 for layer in LAYERS} for eid in sorted(masks)}
    features, sources, repairs = [], [], []
    counts = {eid: {layer: 0 for layer in LAYERS} for eid in sorted(masks)}
    for layer, (filename, blob) in LAYERS.items():
        records, source = acquire(filename, blob)
        sources.append(dict(source, layer=layer, source_feature_count=len(records)))
        for index, record in enumerate(records):
            if not record.get("geometry"):
                continue
            geographic = shape(record["geometry"])
            if geographic.is_empty:
                continue
            targets = [eid for eid, window in WINDOWS.items() if intersects(geographic.bounds, window)]
            if not targets:
                continue
            projected = transform(lambda x, y, z=None: frame.from_ll(x, y), geographic)
            if not all(map(math.isfinite, projected.bounds)):
                raise ValueError(f"Non-finite projected geometry: {layer}/{index}")
            if not projected.is_valid:
                projected = make_valid(projected)
                repairs.append([layer, index])
            props = record.get("properties") or {}
            for eid in targets:
                candidates[eid][layer] += 1
                mask = water_masks[eid] if layer == "inland_water" else masks[eid]
                parts = polygon_parts(projected.intersection(mask))
                if not parts:
                    continue
                clipped = unary_union(parts)
                if clipped.is_empty or clipped.area <= 0:
                    continue
                if not clipped.is_valid or clipped.difference(mask).area >= 1e-7:
                    raise ValueError(f"Invalid clipped polygon: {layer}/{index}/{eid}")
                features.append({
                    "entity_id": eid, "layer": layer, "source_feature_index": index,
                    "source_id": props.get("ne_id", props.get("NE_ID")),
                    "source_class": props.get("featurecla", props.get("FEATURECLA")),
                    "name": props.get("name", props.get("NAME")),
                    "geometry": mapping(clipped),
                })
                counts[eid][layer] += 1
    if not all(counts[eid]["ice"] > 0 for eid in ("territory:GL", "territory:NO-SV")):
        raise ValueError("Expected ice coverage missing")
    # Missing lake coverage is a source/coverage finding, not an empty-water claim.
    missing = [eid for eid in counts if counts[eid]["inland_water"] == 0]
    return {
        "schema_version": 1, "status": "clipped_staging_only", "projection": projection,
        "sources": sources, "features": features,
        "coverage": "Natural Earth 1:10m polygons clipped to generalized territory land masks. Not surveyed coastlines or complete hydrography; ice is mapped glaciation, not sea ice or seasonal snow.",
        "validation": {"counts": counts, "geographic_bbox_candidates": candidates,
                       "territories_without_lake_coverage": missing,
                       "invalid_source_polygons_repaired": repairs},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = compile_environment()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps(result["validation"], indent=2))
    print(f"Compiled {len(result['features'])} features, {args.output.stat().st_size} bytes")


if __name__ == "__main__":
    main()
