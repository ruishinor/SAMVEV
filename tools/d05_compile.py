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
    report = json.loads((directory / "validation.json").read_text(encoding="utf-8"))
    source = SOURCES["worldcover"]
    if report["product"] != source["name"] or report["sha256"] != digest(path) or report["outputBytes"] != path.stat().st_size:
        raise ValueError(f"Staged WorldCover does not match its validation report: {path}")
    affine, dims = grid(region, STEP_M)
    with rasterio.open(path) as raster:
        if (raster.count != 1 or raster.shape != dims or raster.dtypes != ("uint8",) or raster.nodata != NODATA or
                raster.crs != rasterio.crs.CRS.from_string(CRS) or not affine.almost_equals(raster.transform, 1e-7)):
            raise ValueError(f"Unexpected WorldCover grid: {path}")
        data = raster.read(1)
    counts = {str(code): int(n) for code, n in zip(*np.unique(data, return_counts=True))}
    available = counts.copy()
    if available.pop(str(NODATA), 0) != report["nodataPixels"] or available != report["classCounts"]:
        raise ValueError(f"WorldCover class counts do not match the validation report: {path}")
    if any(int(code) not in source["validCodes"] for code in available):
        raise ValueError(f"Unexpected WorldCover class: {path}")
    tx, ty = (round(value / SPAN_KM) for value in region["bounds"][:2])
    if not all(np.isclose(value, i * SPAN_KM, rtol=0, atol=1e-9) for value, i in zip(region["bounds"][:2], (tx, ty))):
        raise ValueError(f"WorldCover pilot grid is not aligned to terrain tiles: {path}")
    tiles = []
    for row in range(0, dims[0], SAMPLES):
        for col in range(0, dims[1], SAMPLES):
            tile = data[row:row + SAMPLES, col:col + SAMPLES]
            tiles.append(write_tile(output / "tiles", b"NCL1", tx + col // SAMPLES, ty + row // SAMPLES, tile, compress=True))
    return dict(id=region["id"], bounds=region["bounds"], sourceSha256=report["sha256"], classCounts=counts), tiles


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "web/terrain/landcover")
    output = parser.parse_args().output
    terrain = json.loads((ROOT / "web/terrain/index.json").read_text(encoding="utf-8"))
    if terrain["tileSpanKm"] != SPAN_KM:
        raise ValueError("The terrain grid has changed")
    regions, tiles = [], []
    for region in REGIONS.values():
        report, records = compile_region(region, output)
        regions.append(report)
        tiles.extend(records)
    source = SOURCES["worldcover"]
    save_json(output / "index.json", dict(
        version=1, projection=terrain["projection"], tileSpanKm=SPAN_KM, spacingM=STEP_M, samples=SAMPLES,
        source=source["name"], year=source["year"], license=source["licenseUrl"], doi=source["doi"],
        attribution=source["attribution"], changes="Cropped, reprojected and encoded on the NordicCiv grid.",
        classes=source["codes"], nodata=NODATA, regions=regions, tiles=tiles))
    print(f"{len(tiles)} tiles, {sum(t['bytes'] for t in tiles):,} bytes")


if __name__ == "__main__":
    main()
