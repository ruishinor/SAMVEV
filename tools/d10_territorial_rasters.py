"""Bounded D10 raster pilots in the existing Nordic LAEA frame.

Four 3.84 km square, 120 m cell-centred staging rasters. This is not broad territorial
coverage. Existing D05 source-window and D02 elevation sampling code is reused.
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
import rasterio
from shapely import contains_xy, make_valid
from shapely.geometry import shape

from pipeline import terrain_pilot as dem
from pipeline.core.geo import Frame
from tools import d05_landcover as cover

STEP = 120
SPAN = 3.84
PILOTS = [
    ("faroe-torshavn", "territory:FO", "Tórshavn"),
    ("greenland-nuuk", "territory:GL", "Nuuk"),
    ("svalbard-longyearbyen", "territory:NO-SV", "Longyearbyen"),
    ("jan-mayen-interior", "territory:NO-JM", None),
]


def write_height(path, values, transform):
    with rasterio.open(path, "w", driver="GTiff", width=values.shape[1], height=values.shape[0],
                       count=1, dtype="int16", crs=cover.CRS, transform=transform,
                       nodata=-32768, compress="deflate") as dst:
        dst.write(values, 1)
        dst.scales = (0.25,)
        dst.units = ("m",)


def prepare(out):
    overview = json.loads((dem.ROOT / "data/prepared/d10/north-atlantic-overview.json").read_text(encoding="utf-8"))
    p = overview["projection"]
    if any(p[k] != cover.PROJ[k] for k in ("proj4", "x0_km", "y1_km")):
        raise ValueError("Raster and territorial frames differ")
    frame = Frame(p["x0_km"], p["y1_km"])
    masks = {r["entity_id"]: make_valid(shape(r["geometry"])) for r in overview["land"]}
    manifest = {"schema_version": 1, "status": "pilot_staging_only", "projection": p,
                "spacing_m": STEP, "extent_km": SPAN,
                "coverage": "Four local pilots, not complete territorial elevation or land cover.",
                "regions": []}
    for rid, eid, name in PILOTS:
        land = masks[eid]
        if name:
            place = next(r for r in overview["places"] if r["entity_id"] == eid and r["name"] == name)
            cx, cy = place["xy"]
            anchor = {"place_id": place["id"], "name": name}
        else:
            point = land.representative_point()
            cx, cy = point.x, point.y
            anchor = {"method": "representative interior point of staged map unit"}
        l, t = math.floor(cx / SPAN) * SPAN, math.floor(cy / SPAN) * SPAN
        region = {"id": rid, "bounds": [l, t, l + SPAN, t + SPAN]}
        folder = out / rid
        folder.mkdir(parents=True, exist_ok=True)
        transform, dims = cover.grid(region, STEP)
        x, y = np.meshgrid(l + (np.arange(dims[1]) + .5) * STEP / 1000,
                           t + (np.arange(dims[0]) + .5) * STEP / 1000)
        land_cells = contains_xy(land, x, y)
        report = {"id": rid, "entity_id": eid, "anchor": anchor,
                  "bounds_map_km": region["bounds"], "shape": list(dims),
                  "land_cells": int(land_cells.sum()), "sources": {}}
        manifest["regions"].append(report)
        if not land_cells.any():
            report["status"] = "no land cells in generalized mask"
            continue
        mask_path = folder / "land-mask.tif"
        cover.write_tif(mask_path, land_cells.astype("uint8"), transform, cover.CRS, 255)
        report["mask"] = {"file": mask_path.name, "sha256": cover.digest(mask_path),
                          "meaning": "Generalized polygon mask; 1 inside, 0 outside, 255 NoData"}
        try:
            heights, sources = dem.sample_region(frame, x, y, False)
            heights[~land_cells] = -32768
            path = folder / "elevation-120m.tif"
            write_height(path, heights, transform)
            report["sources"]["elevation"] = {"status": "prepared", "file": path.name,
                "sha256": cover.digest(path), "bytes": path.stat().st_size,
                "source": "Copernicus GLO-30 Public DSM, 2021 AWS distribution",
                "vertical_datum": "EGM2008", "unit_m": 0.25, "nodata": -32768,
                "range_m": [float(heights[land_cells].min()) / 4, float(heights[land_cells].max()) / 4],
                "attribution": dem.ATTRIBUTION, "license": dem.LICENSE_URL,
                "liability": dem.LIABILITY, "resampling": "bilinear point samples",
                "source_windows": sources}
        except Exception as exc:
            report["sources"]["elevation"] = {"status": "unavailable", "error": str(exc)[:500]}
        paths, provenance, failures = [], [], []
        for url in cover.worldcover_urls(region):
            try:
                path, info = cover.crop_worldcover(url, region, out / "cache")
                paths.append(path)
                provenance.append(info)
            except Exception as exc:
                failures.append({"url": url, "error": str(exc)[:500]})
        try:
            if not paths:
                raise ValueError("No accessible WorldCover windows")
            cover.raster_layer(paths, region, "worldcover", STEP, out, provenance)
            path = folder / "worldcover-120m.tif"
            with rasterio.open(path) as src:
                values = src.read(1)
            valid = land_cells & np.isin(values, cover.SOURCES["worldcover"]["validCodes"])
            if not valid.any():
                raise ValueError("No valid WorldCover observations inside generalized land mask")
            counts = {str(int(k)): int(v) for k, v in zip(*np.unique(values[valid], return_counts=True))}
            report["sources"]["land_cover"] = {"status": "prepared", "file": path.name,
                "sha256": cover.digest(path), "bytes": path.stat().st_size, "nodata": cover.NODATA,
                "land_class_counts": counts, "land_nodata_cells": int(land_cells.sum() - valid.sum()),
                "unavailable_windows": failures, "source": cover.SOURCES["worldcover"],
                "resampling": "nearest source pixel"}
        except Exception as exc:
            report["sources"]["land_cover"] = {"status": "unavailable", "error": str(exc)[:500],
                                                "unavailable_windows": failures}
    cover.save_json(out / "manifest.json", manifest)
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    if not any(s["status"] == "prepared" for r in manifest["regions"] for s in r["sources"].values()):
        raise RuntimeError("No pilot source acquired; see manifest")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    prepare(parser.parse_args().out)
