"""Compile the staged N50 geometry and verified source classes on the terrain tile grid."""
import argparse
import gzip
import hashlib
import json
import struct
from collections import Counter
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from pyogrio.raw import read
from pyproj import Transformer
from rasterio.features import rasterize
from rasterio.warp import transform_bounds
from shapely import from_wkb, make_valid
from shapely.geometry import box, shape
from shapely.geometry.polygon import orient
from shapely.ops import transform
from shapely.strtree import STRtree

from d04_water_prep import CRS, REGIONS, ROOT, bounds, digest, parts, save_json
from d05_landcover import grid

SPAN_KM = 3.84
STEP_M = 10
SAMPLES = round(SPAN_KM * 1000 / STEP_M)
PILOTS = ("aurland", "oslo-lillestrom")
WATER = {"havflate": 2, "innsjø": 3, "innsjøregulert": 4, "elv": 5, "elvbekk": 5}
LAND = {"alpinbakke", "bymessigbebyggelse", "dyrketmark", "golfbane", "gravplass", "hyttefelt",
        "industriområde", "lufthavn", "myr", "park", "rullebane", "skjær", "skog", "snøisbre",
        "sportidrettplass", "steinbrudd", "steintipp", "tettbebyggelse", "tregruppe", "åpentområde"}
CLASSES = {0: "unknown", 1: "land", 2: "sea", 3: "lake", 4: "reservoir", 5: "river", 6: "water"}


def read_stage(directory, metadata, role, forward):
    ref = metadata["layers"][role]
    path = directory / ref["file"]
    if path.stat().st_size != ref["bytes"] or digest(path) != ref["sha256"]:
        raise ValueError(f"Staged layer checksum mismatch: {path}")
    with gzip.open(path, "rt", encoding="utf-8") as source:
        features = json.load(source)["features"]
    return [make_valid(transform(forward, shape(f["geometry"]))) for f in features]


def read_classes(region, acquisition, archives):
    selected = []
    extent = box(*bounds(region))
    counts = Counter()
    for spec in acquisition["inputs"]:
        path = archives / spec["file"]
        if path.stat().st_size != spec["bytes"] or digest(path) != spec["sha256"]:
            raise ValueError(f"N50 archive checksum mismatch: {path}")
        with ZipFile(path) as archive:
            database = next(n[:n.index(".gdb/") + 4] for n in archive.namelist() if ".gdb/" in n)
        epsg = "EPSG:" + path.name.split("_")[-3]
        meta, _, geometries, (names,) = read(
            f"/vsizip/{path.resolve().as_posix()}/{database}", layer="N50_Arealdekke_omrade",
            bbox=transform_bounds(CRS, epsg, *extent.bounds, densify_pts=41), columns=["objtype"])
        if meta["crs"] != epsg:
            raise ValueError(f"N50 projection differs from the archive name: {path}")
        project = Transformer.from_crs(epsg, CRS, always_xy=True).transform
        for wkb, name in zip(geometries, names):
            name = name.casefold()
            code = WATER.get(name, 1 if name in LAND else 0)
            if not wkb:
                continue
            polygon = make_valid(transform(project, from_wkb(wkb))).intersection(extent)
            for part in parts(polygon, "Polygon"):
                counts[name] += 1
                if code:
                    selected.append((orient(part, sign=1.0), code))
    return selected, counts


def encode_raster(data):
    flat = np.ascontiguousarray(data, dtype=np.uint8).ravel()
    breaks = np.flatnonzero(flat[1:] != flat[:-1]) + 1
    payload = bytearray()
    start = 0
    for end in (*breaks, flat.size):
        while start < end:
            count = min(int(end) - start, 65535)
            payload.extend(struct.pack("<HB", count, flat[start]))
            start += count
    return payload


def write_tile(directory, tag, x, y, data, lines=()):
    raster = encode_raster(data)
    payload = bytearray(struct.pack("<4sI", tag, len(raster)))
    payload.extend(raster)
    for coords in lines:
        payload.extend(struct.pack("<H", len(coords)))
        payload.extend(coords.astype("<u2").tobytes())
    path = directory / f"{x}-{y}.bin"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)
    sha = digest(path)
    final = path.with_name(f"{x}-{y}-{sha[:12]}.bin")
    path.replace(final)
    return dict(level=0, x=x, y=y, key=f"0-{x}-{y}", path=f"tiles/{final.name}", bytes=len(payload), sha256=sha)


def compile_region(region_id, staging, archives, output):
    directory = staging / region_id
    metadata = json.loads((directory / "finalization.json").read_text(encoding="utf-8"))
    acquisitions = directory / "acquisition.json"
    acquisition_bytes = acquisitions.read_bytes().replace(b"\r\n", b"\n")
    acquisition_hash = hashlib.sha256(acquisition_bytes).hexdigest()
    if acquisition_hash != metadata["sourceReportSha256"]:
        raise ValueError("N50 acquisition report checksum mismatch")
    acquisition = json.loads(acquisition_bytes)
    region = REGIONS[region_id]
    forward = Transformer.from_crs("EPSG:4326", CRS, always_xy=True).transform
    staged_polygons = [orient(p, sign=1.0) for g in read_stage(directory, metadata, "water-area", forward)
                       for p in parts(g, "Polygon")]
    visible_lines = read_stage(directory, metadata, "water-line-visible", forward)
    # Verify the retained originals as well. Only the visible portions are compiled into draw tiles.
    read_stage(directory, metadata, "water-line", forward)
    selected, counts = read_classes(region, acquisition, archives)
    affine, dims = grid(region, STEP_M)
    known = rasterize(sorted(selected, key=lambda entry: entry[1]), out_shape=dims, transform=affine)
    staged = rasterize(staged_polygons, out_shape=dims, transform=affine)
    disagreement = int(np.count_nonzero((known >= 2) & (staged == 0)))
    staged_without_class = int(np.count_nonzero((staged != 0) & (known < 2)))
    # Keep the staged water footprint. Recovered N50 classes describe its mapped water pixels.
    known[(known >= 2) & (staged == 0)] = 0
    known[(staged != 0) & (known < 2)] = 6
    line_index = STRtree(visible_lines)
    left, _, _, top = bounds(region)
    tx, ty = (round(value / SPAN_KM) for value in region["bounds"][:2])
    assert all(np.isclose(value, index * SPAN_KM, rtol=0, atol=1e-9)
               for value, index in zip(region["bounds"][:2], (tx, ty)))
    tiles = []
    for row in range(0, dims[0], SAMPLES):
        for col in range(0, dims[1], SAMPLES):
            tile = known[row:row + SAMPLES, col:col + SAMPLES]
            x0, y0 = left + col * STEP_M, top - row * STEP_M
            tile_bounds = box(x0, y0 - SPAN_KM * 1000, x0 + SPAN_KM * 1000, y0)
            streams = []
            for k in sorted(line_index.query(tile_bounds)):
                for line in parts(visible_lines[k].intersection(tile_bounds), "LineString"):
                    coords = np.asarray(line.coords)
                    quantized = np.rint((coords - [x0, y0]) * [10, -10]).clip(0, 38400)
                    if len(quantized) > 65535:
                        raise ValueError("Stream exceeds tile vertex limit")
                    streams.append(quantized)
            tiles.append(write_tile(output / "tiles", b"NCW1", tx + col // SAMPLES, ty + row // SAMPLES, tile, streams))
    report = dict(id=region_id, bounds=region["bounds"], sourceRecords=dict(counts),
                  cells={CLASSES[value]: int(n) for value, n in zip(*np.unique(known, return_counts=True))},
                  stagedWithoutRecoveredClass=staged_without_class, recoveredWaterOutsideStaged=disagreement,
                  acquisitionSha256=acquisition_hash, stagedLayers=metadata["layers"])
    return report, tiles


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=ROOT / "web/terrain/water")
    args = parser.parse_args()
    terrain = json.loads((ROOT / "web/terrain/index.json").read_text(encoding="utf-8"))
    if terrain["tileSpanKm"] != SPAN_KM:
        raise ValueError("The terrain grid has changed")
    reports, tiles = [], []
    for region in PILOTS:
        report, records = compile_region(region, ROOT / "data/prepared/d04/n50", args.archives, args.output)
        reports.append(report)
        tiles.extend(records)
    save_json(args.output / "index.json", dict(
        version=1, projection=terrain["projection"], tileSpanKm=SPAN_KM, spacingM=STEP_M, samples=SAMPLES,
        source="Kartverket N50 Kartdata", license="https://creativecommons.org/licenses/by/4.0/",
        attribution="Kartverket, N50 Kartdata, CC BY 4.0. Cropped, transformed and sampled on the NordicCiv grid.",
        classes=CLASSES, regions=reports, tiles=tiles))
    print(f"{len(tiles)} tiles, {sum(t['bytes'] for t in tiles):,} bytes")


if __name__ == "__main__":
    main()
