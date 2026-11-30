"""Compile static D06 runtime tiles from the pinned, validated mixed/detail tiles."""

import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
from io import BytesIO
import json
from pathlib import Path
import subprocess

from shapely.geometry import Polygon


# The D06 draft holds byte-for-byte copies of the original W04/R02 tiles and the
# runtime projection. Always read the inputs from that commit, even on a rerun.
INPUT_REVISION = "27ba527f278539bc8d5986c490ddb99b93a12b1f"
ROOT = "web/terrain/buildings"
ROLES = {
    "n50": {"building-area", "building-point", "roof-edge"},
    "osm/herning": {"building-area"},
    "overture/oslo-lillestrom": {"building-area"},
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source(path):
    return subprocess.check_output(["git", "show", f"{INPUT_REVISION}:{path}"])


def compact_outline(feature, bounds):
    geometry = feature["geometry"]
    original = geometry["coordinates"]
    west, south, east, north = bounds
    # Keep clipped seam coordinates exact so neighboring tiles still join.
    rounded = [[(x if min(abs(x - west), abs(x - east)) < 1e-6 else round(x, 3),
                 y if min(abs(y - south), abs(y - north)) < 1e-6 else round(y, 3))
                for x, y in ring] for ring in original]
    # Preserve tiny clipped fragments and holes when rounding would change topology.
    if all(len(set(ring[:-1])) == len(set(map(tuple, old[:-1])))
           for ring, old in zip(rounded, original)) and Polygon(rounded[0], rounded[1:]).is_valid:
        geometry = {**geometry, "coordinates": rounded}
    return {**feature, "geometry": geometry,
            "attrs": {"kind": feature["kind"], "sourceId": feature["attrs"]["sourceId"]}}


def json_bytes(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode("utf-8")


def compile_pilot(pilot, check, *, input_dir=None, output_dir=None):
    path = f"{ROOT}/{pilot}"
    destination = Path(path) if output_dir is None else output_dir
    input_root = input_dir.resolve() if input_dir is not None else None

    def read_input(name):
        if input_root is None:
            return source(f"{path}/{name}")
        file = (input_root / name).resolve()
        if not file.is_relative_to(input_root):
            raise ValueError("Building source path must remain inside the staged pilot")
        return file.read_bytes()

    manifest = read_input("index.json")
    index = json.loads(manifest)
    roles = ROLES[pilot]
    compact = pilot.startswith("overture/")
    revision, manifest_path = INPUT_REVISION, f"{path}/index.json"
    if input_root is not None:
        projection = json.loads(Path("web/data/world.json").read_bytes())["projection"]
        if (pilot != "n50" or index["version"] != 1 or index["source"] != "Kartverket N50 Kartdata"
                or index["licence"] != "CC BY 4.0" or index["tileSpanKm"] != 3.84
                or index["projection"] != projection["proj4"].replace("+units=km", "+units=m")):
            raise ValueError("Expected validated N50 staging tiles in the Nordic map projection")
        index["projection"] = projection
        revision, manifest_path = index["sourceRevision"], "index.json"
    tiles, counts, identities = [], Counter(), defaultdict(set)
    for descriptor in index["tiles"]:
        raw = read_input(descriptor["path"])
        if len(raw) != descriptor["bytes"] or sha(raw) != descriptor["sha256"]:
            raise ValueError(f"Source checksum mismatch for {pilot}/{descriptor['key']}")
        doc = json.loads(gzip.decompress(raw))
        if doc["key"] != descriptor["key"] or len(doc["features"]) != descriptor["features"]:
            raise ValueError(f"Source tile does not match the index for {pilot}/{descriptor['key']}")
        selected = [f for f in doc["features"] if f["kind"] in roles]
        for f in selected:
            counts[f["kind"]] += 1
            identities[f["kind"]].add(f["id"])
        doc["features"] = [compact_outline(f, descriptor["boundsProjectedM"]) for f in selected] if compact else selected
        buffer = BytesIO()
        with gzip.GzipFile(fileobj=buffer, mode="wb", compresslevel=6, mtime=0) as stream:
            stream.write(json_bytes(doc))
        packed = buffer.getvalue()
        digest = sha(packed)
        tile_path = f"tiles/{doc['key']}-{digest[:12]}.bin"
        tiles.append({**descriptor, **({"level": 0} if input_root is not None else {}),
                      "path": tile_path, "sha256": digest, "bytes": len(packed),
                      "features": len(selected), "sourceTileSha256": descriptor["sha256"]})
        write(destination / tile_path, packed, check)

    unique = {kind: len(ids) for kind, ids in identities.items()}
    if unique != {kind: index["uniqueSourceParts"][kind] for kind in roles}:
        raise ValueError(f"Source ID counts changed for {pilot}")
    if "tileFragments" in index and dict(counts) != {kind: index["tileFragments"][kind] for kind in roles}:
        raise ValueError(f"Source fragment counts changed for {pilot}")
    if "measures" in index:
        index["measures"] = {kind: value for kind, value in index["measures"].items() if kind in roles}
    index.update(tiles=tiles, tileBytes=sum(t["bytes"] for t in tiles),
                 maxTileBytes=max(t["bytes"] for t in tiles), tileCount=len(tiles),
                 uniqueSourceParts=unique, tileFragments=dict(counts),
                 runtimeInput={"revision": revision, "path": manifest_path,
                               "sha256": sha(manifest)})
    if compact:
        index["runtimeCoordinatePrecision"] = "Rounded to 0.001 m where polygon topology is preserved"
    write(destination / "index.json", (json.dumps(index, ensure_ascii=False, indent=2) + "\n").encode("utf-8"), check)
    print(f"{pilot}: {index['tileBytes']:,} bytes in {len(tiles)} tiles")


def write(path, data, check):
    if check:
        actual = path.read_bytes()
        if path.suffix == ".json":
            actual = actual.replace(b"\r\n", b"\n")
        if actual != data:
            raise ValueError(f"Generated bytes differ for {path}")
    else:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="compare output bytes without writing files")
    parser.add_argument("--n50-input", type=Path, help="validated infrastructure staging directory for one N50 pilot")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.n50_input is not None and args.output is not None:
        compile_pilot("n50", args.check, input_dir=args.n50_input, output_dir=args.output)
    elif args.n50_input is not None or args.output is not None:
        parser.error("A staged pilot requires both --n50-input and --output")
    else:
        for pilot in ROLES:
            compile_pilot(pilot, args.check)
