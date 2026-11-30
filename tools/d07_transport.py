"""Extract transport-only LAEA tiles from the validated W04 and R02 snapshots.

No source downloads, coordinate changes, simplification or new feature IDs.
Run from the repository root with the two source directories supplied explicitly.
"""
import argparse
from collections import Counter, defaultdict
import gzip
import hashlib
import json
from pathlib import Path
import re

SPECS = {
    "n50": {
        "pilot": "oslo-lillestrom",
        "revision": "d3cbcb5538474f970554f1fb0575d35d5df77b77",
        "path": "data/prepared/w04/n50/oslo-lillestrom",
        "licence": "CC BY 4.0",
        "roles": {"road", "rail", "ferry", "station", "road-barrier",
                  "dam", "quay", "pier", "floating-pier"},
    },
    "n50-bergen": {
        "pilot": "bergen",
        "revision": "sha256:65020620e2533e42462b80f9cadf94e98962a16d25ff3d83d9be455eea54a726",
        "path": "data/prepared/bergen",
        "licence": "CC BY 4.0",
        "roles": {"road", "rail", "ferry", "station", "quay", "floating-pier"},
    },
    "n50-eidfjord": {
        "pilot": "eidfjord",
        "revision": "sha256:41fac06c916e7796a3470e18f8e02bec749848998309c0fd690eb12675d0c2d6",
        "path": "data/prepared/eidfjord",
        "licence": "CC BY 4.0",
        "roles": {"road", "ferry", "quay"},
    },
    "n50-alesund": {
        "pilot": "alesund",
        "revision": "sha256:adbe6849c6ff63c2c2e03a71f15ccb6a9e1cb2c6853151a4bbe1ebe11564b291",
        "path": "data/prepared/alesund",
        "licence": "CC BY 4.0",
        "roles": {"road", "ferry", "quay", "floating-pier"},
    },
    "osm": {
        "pilot": "herning",
        "revision": "c1b72f571972bfd37fa139605a50414f9970ca5e",
        "path": "data/prepared/r02/laea/osm/herning",
        "licence": "ODbL 1.0",
        "roles": {"road-or-path", "rail", "crossing-point", "bridge", "pier", "quay"},
    },
}
MAX_COMPRESSED = 2 * 1024 * 1024
MAX_DECODED = 32 * 1024 * 1024


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(ok, message):
    if not ok:
        raise ValueError(message)


def json_bytes(obj):
    return json.dumps(obj, ensure_ascii=False, sort_keys=True,
                      allow_nan=False, separators=(",", ":")).encode("utf-8")


def decode(payload):
    # Read at most the permitted output plus one byte, even for gzip expansion.
    import io
    with gzip.GzipFile(fileobj=io.BytesIO(payload)) as stream:
        raw = stream.read(MAX_DECODED + 1)
    require(len(raw) <= MAX_DECODED, "Tile exceeds decoded size limit")
    return json.loads(raw)


def compile_transport(provider, source_dir, output_root, *, runtime=False):
    spec = SPECS[provider]
    source_dir = Path(source_dir)
    original = (source_dir / "index.json").read_bytes()
    index = json.loads(original)
    require(index["version"] == 1 and index["tileSpanKm"] == 3.84
            and index["pilot"] == spec["pilot"] and index["licence"] == spec["licence"],
            "Unexpected staging index")
    require(index["tileCount"] == len(index["tiles"]), "Index tile count mismatch")
    require(len(index["tiles"]) <= 64, "Unexpected pilot size")
    selected = spec["roles"]
    source_counts = Counter()
    source_ids = defaultdict(set)
    result_counts = Counter()
    result_ids = defaultdict(set)
    records, outputs, keys = [], [], set()
    output = Path(output_root) / provider / spec["pilot"]
    for entry in index["tiles"]:
        key = entry["key"]
        require(key == f"0-{entry['x']}-{entry['y']}" and
                re.fullmatch(r"0-[0-9]+-[0-9]+", key) and key not in keys,
                "Invalid or repeated tile key")
        keys.add(key)
        digest = entry["sha256"]
        require(re.fullmatch(r"[0-9a-f]{64}", digest) and
                entry["path"] == f"tiles/{key}-{digest[:12]}.json.gz",
                "Unexpected tile filename")
        require(0 < entry["bytes"] <= MAX_COMPRESSED, "Unexpected tile size")
        path = source_dir / entry["path"]
        require(path.stat().st_size == entry["bytes"], "Source tile size mismatch")
        data = path.read_bytes()
        require(sha(data) == digest, "Source tile hash mismatch")
        tile = decode(data)
        require(tile["version"] == 1 and tile["key"] == key and
                len(tile["features"]) == entry["features"], "Source tile count mismatch")
        chosen = []
        parts = set()
        for feature in tile["features"]:
            role = feature["kind"]
            if role not in selected:
                continue
            ident = feature["id"]
            part = feature["part"]
            require(isinstance(ident, str) and ident and type(part) is int
                    and part >= 0 and part not in parts, "Invalid feature identity")
            parts.add(part)
            require(feature["geometry"]["type"] in {"Point", "LineString", "Polygon"},
                    "Unsupported transport geometry")
            require(isinstance(feature["attrs"], dict), "Missing source attributes")
            if (provider == "n50" or provider.startswith("n50-")) and role in {"road", "rail", "ferry"}:
                require(feature["medium"] in {"ground", "elevated", "underground",
                        "enclosed", "unknown"}, "Unexpected N50 transport medium")
            source_counts[role] += 1
            source_ids[role].add(ident)
            # Preserve the entire row, including original tile-local part number.
            chosen.append(feature)
        packed = gzip.compress(json_bytes({"version": 1, "key": key, "features": chosen}),
                               compresslevel=6, mtime=0)
        readback = decode(packed)
        require(readback["features"] == chosen, "Transport tile readback mismatch")
        for feature in readback["features"]:
            result_counts[feature["kind"]] += 1
            result_ids[feature["kind"]].add(feature["id"])
        hash_ = sha(packed)
        extension = "bin" if runtime else "json.gz"
        filename = f"tiles/{key}-{hash_[:12]}.{extension}"
        records.append({**entry, **({"level": 0} if runtime else {}),
                        "path": filename, "sha256": hash_, "bytes": len(packed),
                        "features": len(chosen), "sourceTileSha256": digest})
        outputs.append((filename, packed))
    expected = Counter({k: v for k, v in index["tileFragments"].items() if k in selected})
    expected_ids = {k: v for k, v in index["uniqueSourceParts"].items() if k in selected}
    require(source_counts == result_counts == expected, "Transport fragment totals changed")
    require(source_ids == result_ids and {k: len(v) for k, v in result_ids.items()}
            == expected_ids, "Transport source-part totals changed")
    # Keep the original manifest for full provenance. The new manifest describes
    # only the selected transport geometry and cannot authorize legacy suppression.
    manifest = {k: index[k] for k in ("version", "pilot", "source", "licence",
                "licenceUrl", "attribution", "boundsMapKm", "boundsProjectedM",
                "projection", "coordinateUnits", "tileSpanKm", "coverage")}
    manifest.update(sourceRevision=spec["revision"], sourceIndexSha256=sha(original),
                    sourceIndexPath="source-index.json" if runtime else spec["path"] + "/index.json",
                    uniqueSourceParts=expected_ids, tileFragments=dict(result_counts),
                    tileCount=len(records), tileBytes=sum(t["bytes"] for t in records),
                    maxTileBytes=max(t["bytes"] for t in records),
                    replacementCoverage=False, tiles=records)
    output.mkdir(parents=True, exist_ok=True)
    tile_dir = output / "tiles"
    tile_dir.mkdir(exist_ok=True)
    for old in tile_dir.glob("*.json.gz"):
        old.unlink()
    for filename, packed in outputs:
        target = output / filename
        target.write_bytes(packed)
        require(sha(target.read_bytes()) == sha(packed), "Written tile hash mismatch")
    (output / "source-index.json").write_bytes(original)
    (output / "index.json").write_bytes(json_bytes(manifest) + b"\n")
    print(json.dumps({"provider": provider, "pilot": spec["pilot"],
                      "sourceParts": expected_ids, "fragments": dict(result_counts),
                      "tiles": len(records), "bytes": manifest["tileBytes"],
                      "largestTile": manifest["maxTileBytes"]}, ensure_ascii=False))
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("provider", choices=SPECS)
    parser.add_argument("source_dir", type=Path)
    parser.add_argument("--output", type=Path, default=Path("data/prepared/d07"))
    parser.add_argument("--runtime", action="store_true", help="write tile descriptors and filenames for the WebGL loader")
    args = parser.parse_args()
    compile_transport(args.provider, args.source_dir, args.output, runtime=args.runtime)
