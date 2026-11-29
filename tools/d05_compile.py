"""Convert the verified WorldCover pilot TIFFs to viewport-loaded terrain tiles."""
import argparse
import json
from pathlib import Path

import numpy as np
import rasterio

from d05_landcover import CRS, NODATA, REGIONS, ROOT, SOURCES, digest, grid, save_json
from surface_tiles import SAMPLES, SPAN_KM, STEP_M, write_tile


def compile_region(region, output):
    directory = ROOT / "data/prepared/d05" / region["id"]
    path = directory / "worldcover-10m.tif"
    source = SOURCES["worldcover"]
    legacy_report = directory / "validation.json"
    if legacy_report.exists():
        report = json.loads(legacy_report.read_text(encoding="utf-8"))
        expected_counts = {**report["classCounts"], str(NODATA): report["nodataPixels"]}
        expected_counts = {code: n for code, n in expected_counts.items() if n}
        product, size = report["product"], report["outputBytes"]
    else:
        report = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
        product, size = report["source"]["name"], report["bytes"]
        expected_counts = report["codeCounts"]
        if (report["region"] != region["id"] or report["boundsMapKm"] != region["bounds"] or
                report["gridSpacingM"] != STEP_M or report["unknownInputCodes"] or str(NODATA) in expected_counts):
            raise ValueError(f"Pilot preparation must have full coverage and known source classes: {path}")
    if product != source["name"] or report["sha256"] != digest(path) or size != path.stat().st_size:
        raise ValueError(f"Staged WorldCover does not match its validation report: {path}")
    affine, dims = grid(region, STEP_M)
    with rasterio.open(path) as raster:
        if (raster.count != 1 or raster.shape != dims or raster.dtypes != ("uint8",) or raster.nodata != NODATA or
                raster.crs != rasterio.crs.CRS.from_string(CRS) or not affine.almost_equals(raster.transform, 1e-7)):
            raise ValueError(f"Unexpected WorldCover grid: {path}")
        data = raster.read(1)
    counts = {str(code): int(n) for code, n in zip(*np.unique(data, return_counts=True))}
    if counts != expected_counts:
        raise ValueError(f"WorldCover class counts do not match the validation report: {path}")
    if any(int(code) not in (*source["validCodes"], NODATA) for code in counts):
        raise ValueError(f"Unexpected WorldCover class: {path}")
    tx, ty = (round(value / SPAN_KM) for value in region["bounds"][:2])
    if not all(np.isclose(value, i * SPAN_KM, rtol=0, atol=1e-9) for value, i in zip(region["bounds"][:2], (tx, ty))):
        raise ValueError(f"WorldCover pilot grid is not aligned to terrain tiles: {path}")
    tiles = []
    for row in range(0, dims[0], SAMPLES):
        for col in range(0, dims[1], SAMPLES):
            tile = data[row:row + SAMPLES, col:col + SAMPLES]
            record = write_tile(output / "tiles", b"NCL1", tx + col // SAMPLES, ty + row // SAMPLES, tile, compress=True)
            if region.get("usePermanentWater"):
                record["usePermanentWater"] = True
            tiles.append(record)
    return dict(id=region["id"], bounds=region["bounds"], sourceSha256=report["sha256"], classCounts=counts), tiles


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "web/terrain/landcover")
    parser.add_argument("--region", choices=REGIONS, help="Refresh one pilot and keep the other shipped tiles")
    args = parser.parse_args()
    output = args.output
    terrain = json.loads((ROOT / "web/terrain/index.json").read_text(encoding="utf-8"))
    if terrain["tileSpanKm"] != SPAN_KM:
        raise ValueError("The terrain grid has changed")
    source = SOURCES["worldcover"]
    index = dict(version=1, projection=terrain["projection"], tileSpanKm=SPAN_KM, spacingM=STEP_M, samples=SAMPLES,
                 source=source["name"], year=source["year"], license=source["licenseUrl"], doi=source["doi"],
                 attribution=source["attribution"], changes="Cropped, reprojected and encoded on the NordicCiv grid.",
                 classes=source["codes"], nodata=NODATA)
    regions, tiles = [], []
    selected = REGIONS.values()
    if args.region:
        current = json.loads((output / "index.json").read_text(encoding="utf-8"))
        if any(current[key] != value for key, value in index.items()):
            raise ValueError("The shipped land cover format or source has changed")
        selected = [REGIONS[args.region]]
        regions = [r for r in current["regions"] if r["id"] != args.region]
        left, top, right, bottom = (round(value / SPAN_KM) for value in selected[0]["bounds"])
        for region in regions:
            l, t, r, b = region["bounds"]
            if l < right * SPAN_KM and t < bottom * SPAN_KM and r > left * SPAN_KM and b > top * SPAN_KM:
                raise ValueError(f"Land cover pilot overlaps existing coverage: {args.region}")
        tiles = [tile for tile in current["tiles"]
                 if not (left <= tile["x"] < right and top <= tile["y"] < bottom)]
    for region in selected:
        elevation = next((r for r in terrain["regions"] if r["id"] == region["id"]), None)
        if not elevation or elevation["bounds"] != region["bounds"]:
            raise ValueError(f"Land cover and elevation bounds differ: {region['id']}")
        report, records = compile_region(region, output)
        regions.append(report)
        tiles.extend(records)
    save_json(output / "index.json", dict(index, regions=regions, tiles=tiles))
    print(f"{len(tiles)} tiles, {sum(t['bytes'] for t in tiles):,} bytes")


if __name__ == "__main__":
    main()
