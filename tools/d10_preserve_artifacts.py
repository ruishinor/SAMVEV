"""Preserve inspected D10 acquisition artifacts without redownloading sources.

The exact archive digests and expected members are fixed. Staging only; no
runtime publication. Execute from the root with the three downloaded archives.
"""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data/prepared/d10/acquired"
REGIONS = ("faroe-torshavn", "greenland-nuuk", "svalbard-longyearbyen", "jan-mayen-interior")
ARCHIVES = {
    "environment": (15290665196, 46212436325, "7c4e0fe899e329d027cfb2d9a11adf681af91d08b0b1dd7cbf665818ed8f0a14",
                    {"d10-environment-10m.json"}),
    "rasters": (15290357213, 46212587435, "7facec26bdede0164fc2ca1a47f44ffbcd2ab30467e74efc91bd69d5edb8fc30",
                {"manifest.json"} | {f"{r}/{f}" for r in REGIONS for f in ("land-mask.tif", "worldcover-120m.json", "elevation-120m.tif", "worldcover-120m.tif")}),
    "infrastructure": (15290537350, 46212908709, "074f417ccde5e2723b60b25875019a9f1b6357874d5ce8dedcbaf8d40f0a8d02",
                       {"manifest.json"} | {f"osm/jan-mayen/{f}" for f in ("features.geojson.gz", "source.json", "source.osm.gz", "validation.json")}),
}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def preserve(folder):
    records = []
    payloads = []
    for name, (artifact, run, sha, expected) in ARCHIVES.items():
        path = folder / f"{name}.zip"
        if path.stat().st_size > 5_000_000 or digest(path.read_bytes()) != sha:
            raise ValueError(f"Artifact checksum or size mismatch: {name}")
        files = []
        with ZipFile(path) as archive:
            entries = archive.infolist()
            if len(entries) != len(expected) or {i.filename for i in entries} != expected:
                raise ValueError(f"Unexpected archive members: {name}")
            if sum(i.file_size for i in entries) > 8_000_000:
                raise ValueError(f"Expanded archive too large: {name}")
            for member in sorted(expected):
                raw = archive.read(member)
                target = OUT / name / member
                payloads.append((target, raw))
                files.append({"path": f"{name}/{member}", "bytes": len(raw), "sha256": digest(raw)})
        records.append({"kind": name, "run_id": run, "artifact_id": artifact, "archive_sha256": sha, "files": files})
    for target, raw in payloads:
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists() and target.read_bytes() != raw:
            raise ValueError(f"Refusing to replace existing differing asset: {target}")
        target.write_bytes(raw)
    manifest = {"schema_version": 1, "status": "staging_only", "archives": records,
                "limitations": ["Generalized land masks and glaciation, no Natural Earth lake coverage.",
                                "Four local raster pilots; coastal disagreements preserved.",
                                "Detailed OSM acquisition only succeeded for Jan Mayen."]}
    (OUT / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def check():
    manifest = json.loads((OUT / "manifest.json").read_text())
    expected = {f"{name}/{member}" for name, (_, _, _, members) in ARCHIVES.items() for member in members}
    actual = set()
    for record in manifest["archives"]:
        artifact, run, sha, _ = ARCHIVES[record["kind"]]
        if (record["artifact_id"], record["run_id"], record["archive_sha256"]) != (artifact, run, sha):
            raise ValueError("Artifact manifest identity mismatch")
        for entry in record["files"]:
            rel = entry["path"]
            if rel not in expected or rel in actual:
                raise ValueError("Unexpected or duplicate manifest path")
            actual.add(rel)
            raw = (OUT / rel).read_bytes()
            if len(raw) != entry["bytes"] or digest(raw) != entry["sha256"]:
                raise ValueError(f"Asset checksum mismatch: {rel}")
    if actual != expected:
        raise ValueError("Asset inventory incomplete")
    print(f"Verified {len(actual)} retained D10 files")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--archives", type=Path)
    args = p.parse_args()
    if args.archives:
        preserve(args.archives)
    check()
