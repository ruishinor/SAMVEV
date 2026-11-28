"""Recover bounded N50 feature staging from the exact D04 archives (no runtime output)."""
import argparse
import gzip
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
from urllib.parse import urlsplit, unquote, urlunsplit
from urllib.request import Request, urlopen
from xml.etree import ElementTree as ET
from zipfile import ZipFile

import fiona
from pyproj import CRS as PyCRS, Transformer
from rasterio.warp import transform_bounds
from shapely import force_2d, make_valid
from shapely.geometry import box, mapping, shape
from shapely.ops import transform
from d04_water_prep import CRS, ROOT, REGIONS, bounds, digest, parts, save_json, MANIFEST

PILOTS = ("oslo-lillestrom", "aurland")
SOURCE = ROOT / "data/prepared/d04/n50"
OUT = ROOT / "data/prepared/w02/n50"
HOST = "nedlasting.geonorge.no"
WATER = {"havflate", "innsjø", "innsjøregulert", "elv", "elvbekk", "flomløp"}
KINDS = ("Point", "LineString", "Polygon")

def norm(text):
    return re.sub(r"[^a-zæøå0-9]", "", str(text).casefold())

def checked_url(url):
    p = urlsplit(url)
    if p.hostname != HOST or p.scheme not in ("http", "https") or p.username or p.password or p.port not in (None, 443):
        raise ValueError("Unexpected source URL: " + url)
    return urlunsplit(("https", p.netloc, p.path, p.query, ""))

def reports():
    result = {}
    for pilot in PILOTS:
        directory = SOURCE / pilot
        raw = (directory / "acquisition.json").read_bytes().replace(b"\r\n", b"\n")
        final = json.loads((directory / "finalization.json").read_text(encoding="utf-8"))
        if hashlib.sha256(raw).hexdigest() != final["sourceReportSha256"]:
            raise ValueError("Acquisition report hash mismatch: " + pilot)
        report = json.loads(raw)
        if report["errors"] or set(report["candidateMunicipalities"]) != {x["municipality"] for x in report["inputs"]}:
            raise ValueError("Incomplete original acquisition: " + pilot)
        for spec in report["inputs"]:
            if not re.fullmatch(r"Basisdata_\d{4}_[^/\\]+_2583[23]_N50Kartdata_FGDB\.zip", spec["file"]):
                raise ValueError("Unexpected archive name")
            if not re.fullmatch(r"[0-9a-f]{64}", spec["sha256"]) or spec["bytes"] <= 0:
                raise ValueError("Invalid original hash or size")
        result[pilot] = (report, final["sourceReportSha256"])
    return result

def valid_archive(path, spec):
    return path.is_file() and path.stat().st_size == spec["bytes"] and digest(path) == spec["sha256"]

def feed_links():
    url = checked_url(MANIFEST["sources"]["n50"]["atom"])
    with urlopen(Request(url, headers={"User-Agent": "NordicCiv-W02/1"}), timeout=60) as response:
        checked_url(response.geturl())
        raw = response.read(32 * 1024**2 + 1)
    if len(raw) > 32 * 1024**2:
        raise ValueError("Oversized source feed")
    links = {}
    for node in ET.fromstring(raw).iter():
        href = node.attrib.get("href")
        if not href:
            continue
        name = unquote(urlsplit(href).path.rsplit("/", 1)[-1])
        if name.endswith("_N50Kartdata_FGDB.zip"):
            links.setdefault(name, set()).add(checked_url(href))
    return links

def recover(archive_dir, original, allow_recovery):
    archive_dir.mkdir(parents=True, exist_ok=True)
    urls = None
    records = {}
    for report, _ in original.values():
        for spec in report["inputs"]:
            name = spec["file"]
            if name in records:
                if records[name]["sha256"] != spec["sha256"]:
                    raise ValueError("Conflicting original hashes")
                continue
            path = archive_dir / name
            record = {k: spec[k] for k in ("municipality", "file", "bytes", "sha256", "orderDate")}
            if path.exists() and not valid_archive(path, spec):
                raise ValueError("Existing archive differs from original: " + name)
            if not path.exists():
                if not allow_recovery:
                    raise FileNotFoundError(path)
                if urls is None:
                    urls = feed_links()
                matches = urls.get(name, set())
                if len(matches) != 1:
                    raise ValueError("No unique preserved feed filename: " + name)
                url = next(iter(matches))
                tmp = path.with_suffix(".part")
                try:
                    with urlopen(Request(url, headers={"User-Agent": "NordicCiv-W02/1"}), timeout=90) as response, tmp.open("wb") as out:
                        checked_url(response.geturl())
                        total = 0
                        while chunk := response.read(1024**2):
                            total += len(chunk)
                            if total > spec["bytes"]:
                                raise ValueError("Changed archive size: " + name)
                            out.write(chunk)
                    if not valid_archive(tmp, spec):
                        raise ValueError("Recovered archive differs from original: " + name)
                    tmp.replace(path)
                finally:
                    tmp.unlink(missing_ok=True)
                record["recoveryUrl"] = url
            record["hashVerified"] = True
            records[name] = record
            print("Verified", name, flush=True)
    return records

def database_uri(path):
    with ZipFile(path) as archive:
        databases = {n[:n.lower().index(".gdb/") + 4] for n in archive.namelist() if ".gdb/" in n.lower()}
        if len(databases) != 1 or sum(i.file_size for i in archive.infolist()) > 600 * 1024**2:
            raise ValueError("Unexpected FileGDB archive structure: " + path.name)
    return "zip://" + str(path.resolve()) + "!" + next(iter(databases))

def theme(layer):
    name = norm(layer)
    if "samferdsel" in name:
        return "transport"
    if "bygning" in name or "anlegg" in name:
        return "structures"
    if "arealdekke" in name:
        return "land-cover"
    return None

def extract(pilot, report, archive_dir, target):
    region = REGIONS[pilot]
    extent = box(*bounds(region))
    back = Transformer.from_crs(CRS, "EPSG:4326", always_xy=True).transform
    forward = Transformer.from_crs("EPSG:4326", CRS, always_xy=True).transform
    inventory, features, counts, stats = [], {}, {}, Counter()
    for spec in report["inputs"]:
        uri = database_uri(archive_dir / spec["file"])
        for layer in fiona.listlayers(uri):
            with fiona.open(uri, layer=layer) as src:
                role = theme(layer)
                fields = dict(src.schema["properties"])
                cls = next((f for f in fields if norm(f) in {"objtype", "objekttype", "featuretype"}), None)
                info = dict(archive=spec["file"], layer=layer, geometry=src.schema["geometry"],
                            fields=fields, crs=src.crs_wkt, sourceFeatureCount=len(src), theme=role,
                            classField=cls, bboxClasses={}, clippedClasses={})
                inventory.append(info)
                if role is None:
                    continue
                if not src.crs or not cls:
                    info["skippedReason"] = "missing spatial CRS or explicit object class field"
                    stats["unclassifiedLayers"] += 1
                    continue
                expected = PyCRS.from_epsg(int(spec["file"].split("_")[-3]))
                if not PyCRS.from_user_input(src.crs_wkt or src.crs).equals(expected, ignore_axis_order=True):
                    raise ValueError("Unexpected source CRS: " + layer)
                crs = src.crs_wkt or src.crs
                project = Transformer.from_crs(crs, CRS, always_xy=True).transform
                bb = transform_bounds(CRS, crs, *extent.bounds, densify_pts=41)
                observed, clipped = Counter(), Counter()
                for f in src.filter(bbox=bb):
                    props = dict(f["properties"])
                    label = props.get(cls)
                    observed[str(label)] += 1
                    if label is None:
                        stats["missingClass"] += 1
                        continue
                    if role == "land-cover" and norm(label) in WATER:
                        continue
                    if f["geometry"] is None:
                        stats["nullGeometry"] += 1
                        continue
                    original_geom = force_2d(shape(f["geometry"]))
                    original_kinds = [kind for kind in KINDS if any(parts(original_geom, kind))]
                    g = transform(project, original_geom)
                    if not g.is_valid:
                        stats["inputRepaired"] += 1
                        g = make_valid(g)
                    g = g.intersection(extent)
                    output_parts = []
                    for kind in original_kinds:
                        for part in parts(g, kind):
                            for exported in parts(make_valid(transform(back, part)), kind):
                                if exported.is_empty or not exported.is_valid:
                                    raise ValueError("Invalid output")
                                projected = transform(forward, exported)
                                if not extent.buffer(0.05).covers(projected):
                                    raise ValueError("Output outside pilot")
                                output_parts.append(exported)
                    if not output_parts:
                        continue
                    clipped[str(label)] += 1
                    for i, geom in enumerate(output_parts):
                        key = (role, geom.geom_type)
                        feature = dict(type="Feature", id=f'{spec["file"]}:{layer}:{f.id}:{i}',
                                       geometry=mapping(geom), properties=dict(sourceArchive=spec["file"],
                                       sourceLayer=layer, sourceFID=str(f.id), sourceClass=label,
                                       sourceProperties=props))
                        features.setdefault(key, []).append(feature)
                        counts.setdefault(key, Counter())[str(label)] += 1
                info["bboxClasses"] = dict(observed)
                info["clippedClasses"] = dict(clipped)
    if not features:
        raise ValueError("No clipped features")
    target.mkdir(parents=True, exist_ok=True)
    outputs = []
    for (role, kind), rows in sorted(features.items()):
        rows.sort(key=lambda x: x["id"])
        if len({f["id"] for f in rows}) != len(rows):
            raise ValueError("Duplicate source-scoped identifiers")
        path = target / f"{role}-{kind.lower()}.geojson.gz"
        raw = json.dumps(dict(type="FeatureCollection", features=rows), ensure_ascii=False,
                         allow_nan=False, separators=(",", ":"), default=str).encode("utf-8")
        path.write_bytes(gzip.compress(raw, compresslevel=6, mtime=0))
        with gzip.open(path, "rt", encoding="utf-8") as stream:
            verified = json.load(stream)["features"]
        for f in verified:
            geom = shape(f["geometry"])
            if geom.geom_type != kind or geom.is_empty or not geom.is_valid or not extent.buffer(0.05).covers(transform(forward, geom)):
                raise ValueError("Read-back validation failed")
        outputs.append(dict(file=path.name, theme=role, geometry=kind, features=len(verified),
                            classes=dict(counts[(role, kind)]), invalid=0, bytes=path.stat().st_size,
                            uncompressedBytes=len(raw), sha256=digest(path)))
    save_json(target / "coverage.json", dict(pilot=pilot, boundsMapKm=region["bounds"],
              boundsProjectedM=list(extent.bounds), projection=CRS, exportCRS="EPSG:4326",
              sourceArchiveCount=len(report["inputs"]), coverageStatus="municipal bbox selection; completeness unverified",
              statistics=dict(stats), layers=inventory, outputs=outputs))
    return outputs

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, default=ROOT / "data/raw/d04-n50-source")
    parser.add_argument("--recover", action="store_true", help="Allow exact-filename, original-hash recovery via preserved Geonorge feed")
    args = parser.parse_args()
    original = reports()
    records = recover(args.archives, original, args.recover)
    if len(records) != 15 or sum(x["bytes"] for x in records.values()) != 96850418:
        raise ValueError("Unexpected acquisition archive set")
    if OUT.exists():
        raise ValueError("Output already exists; preserve prior staging before regeneration")
    outputs = {}
    for pilot, (report, _) in original.items():
        outputs[pilot] = extract(pilot, report, args.archives, OUT / pilot)
    save_json(OUT / "sources.json", dict(source="Kartverket N50 Kartdata", licence="CC BY 4.0",
              licenceUrl="https://creativecommons.org/licenses/by/4.0/",
              attribution="Kartverket N50 Kartdata, clipped and transformed",
              sourceReference=MANIFEST["sources"]["n50"]["metadata"],
              sourceFeed=MANIFEST["sources"]["n50"]["atom"],
              originalReportHashes={k: v[1] for k,v in original.items()},
              archives=list(records.values()), outputs=outputs))
    print(json.dumps({p: [{"file": x["file"], "features": x["features"], "bytes": x["bytes"]} for x in rows] for p, rows in outputs.items()}))

if __name__ == "__main__":
    main()
