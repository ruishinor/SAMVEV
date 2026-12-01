"""Offline compatibility pilot: official Faroese vectors to current D10 detail packet.

No network, no runtime publication, no source repair or inferred routing.
"""
from __future__ import annotations
import argparse
import gzip
import hashlib
import json
from pathlib import Path
from shapely.geometry import box, shape, mapping
from shapely.ops import transform, unary_union
from pipeline.core.geo import Frame

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "data/prepared/faroe"
CURRENT = ROOT / "web/data/territory-detail"
TERMS = "https://www.foroyakort.fo/um-foeroyakort/terms-and-conditions-in-english"
ATTRIBUTION = "Data from the Faroese Environment Agency, Umhvørvisstovan:"
LAYERS = {"islands":"Polygon", "roads":"LineString", "buildings":"Polygon"}
MAX_DECODE = 128 * 1024 * 1024

def read(path):
    return json.loads(path.read_bytes())

def load(layer):
    folder = SOURCE / layer
    meta = read(folder / "manifest.json")
    item = meta["payload"]
    raw = (folder / item["file"]).read_bytes()
    if len(raw) != item["bytes"] or hashlib.sha256(raw).hexdigest() != item["sha256"]:
        raise ValueError(f"{layer}: retained source hash mismatch")
    if meta["source"] != "Umhvørvisstovan" or meta["terms"] != TERMS or meta["outputCRS"] != "EPSG:4326":
        raise ValueError(f"{layer}: source contract mismatch")
    with gzip.open(folder / item["file"], "rb") as stream:
        decoded = stream.read(MAX_DECODE + 1)
    if len(decoded) > MAX_DECODE:
        raise ValueError("Decoded source exceeds bounded input")
    rows = json.loads(decoded)["features"]
    if len(rows) != meta["sourceIds"] or len({x["id"] for x in rows}) != len(rows):
        raise ValueError(f"{layer}: source inventory mismatch")
    if any(not x["id"].startswith("us:" + layer + ":") for x in rows):
        raise ValueError(f"{layer}: source ID mismatch")
    return meta, rows

def parts(g, kind):
    if g.is_empty:
        return
    if g.geom_type == kind:
        yield g
    elif hasattr(g, "geoms"):
        for child in g.geoms:
            yield from parts(child, kind)

def grade_separated(attrs):
    """Omit crossings the current surface renderer cannot distinguish."""
    return (
        attrs.get("tunnel") == 1
        or attrs.get("road_elevation_type") in {1, 3, 5, 7}
        or attrs.get("from_elevation_level") in {-2, -1, 1, 2}
        or attrs.get("to_elevation_level") in {-2, -1, 1, 2}
    )

def build():
    idx = read(CURRENT / "index.json")
    current = next(x for x in idx["details"] if x["id"] == "torshavn")
    bounds = current["bounds"]
    extent = box(*bounds)
    proj = idx["projection"]
    frame = Frame(proj["x0_km"], proj["y1_km"])
    old = read(CURRENT / current["packet"]["file"])
    if old["bounds"] != bounds or {x["kind"] for x in old["features"]} != {"water-area", "waterway-line"}:
        raise ValueError("Expected current water-only pilot")
    # Source envelope is a query window, not a coverage boundary.
    # Check its declared extent encompasses the current pilot; do not extrapolate.
    meta = {}
    rows = {}
    for layer in LAYERS:
        meta[layer], rows[layer] = load(layer)
        envelope = box(*meta[layer]["bboxWgs84"])
        corners = [frame.to_ll(x,y) for x,y in [(bounds[0],bounds[1]),(bounds[0],bounds[3]),(bounds[2],bounds[1]),(bounds[2],bounds[3])]]
        from shapely.geometry import Point
        if not all(envelope.covers(Point(float(lon),float(lat))) for lon,lat in corners):
            raise ValueError(f"{layer}: pilot extends beyond source envelope")
    def project(row):
        g = transform(lambda x,y,z=None: frame.from_ll(x,y), shape(row["geometry"]))
        if not g.is_valid:
            raise ValueError("Invalid retained projected geometry")
        return g.intersection(extent)
    land = unary_union([p for row in rows["islands"] for p in parts(project(row),"Polygon")])
    if land.is_empty or not land.is_valid:
        raise ValueError("No valid official land in pilot")
    # Keep the official vector database independent of OSM water geometry.
    # The renderer must compose the two separately and preserve existing water.
    # The old packet is read only for the baseline inventory above.
    dry = land
    features, counts = [], {}
    for layer in ("buildings","roads"):
        selected = []
        for row in rows[layer]:
            attrs = row["properties"]
            # Existing status only; proposed, under construction and unclassified
            # service features are not included. No named/address attributes published.
            if layer == "buildings":
                if attrs.get("status") != 1:
                    continue
                role = "building-area"
                crossing = False
            else:
                if attrs.get("road_status") != 1 or attrs.get("under_construction") == 1 or attrs.get("road_type") not in {20,30,40,60,70,80,90,93,97,100,110,120,130}:
                    continue
                role = "road-or-path"
                crossing = grade_separated(attrs)
                # This pilot intentionally omits crossings: the current renderer does
                # not preserve the source's grade-separated road semantics.
                if crossing:
                    continue
            clipped = project(row).intersection(dry)
            for k, part in enumerate(parts(clipped, LAYERS[layer])):
                if not part.is_valid or not extent.buffer(1e-8).covers(part):
                    raise ValueError("Invalid bounded detail geometry")
                selected.append({"id":row["id"]+":"+str(k),"kind":role,"geometry":mapping(part)})
        if not selected:
            raise ValueError(f"{layer}: no eligible geometry in pilot")
        counts[layer] = len(selected)
        features.extend(selected)
    if len(features) != len({f["id"] for f in features}):
        raise ValueError("Duplicate detail ID")
    sources = [{"dataset":meta[k]["dataset"],"downloadedUtc":meta[k]["downloadedUtc"],"sha256":meta[k]["payload"]["sha256"],"terms":TERMS} for k in LAYERS]
    packet = {"schema_version":1,"id":"torshavn-official-candidate","entity_id":"territory:FO","bounds":bounds,"features":features,"attribution":ATTRIBUTION,"license":TERMS,"snapshots":[meta[k]["downloadedUtc"] for k in LAYERS],"sources":sources,"status":"staging-only","limitations":["Selected existing buildings and ordinary surface roads within current water-pilot extent; no coverage, routing, grade-separated crossings, actual transport availability or navigation claim.","Clipped only to official island polygons and the pilot extent. Existing OSM water must remain a separate rendered layer; inland-water overlap and visual composition require acceptance before publication."]}
    raw = (json.dumps(packet,ensure_ascii=False,allow_nan=False,separators=(",",":"),sort_keys=True)+"\n").encode()
    if len(raw)>2*1024*1024:
        raise ValueError("Candidate exceeds bounded detail packet size")
    report = {"status":"staging-only","source_counts":{k:meta[k]["sourceIds"] for k in LAYERS},"candidate_counts":counts,"bytes":len(raw),"sha256":hashlib.sha256(raw).hexdigest(),"bounds":bounds,"official_land_km2":land.area,"old_water_feature_count":len(old["features"]),"geometry_clip_sources":["official-islands","pilot-extent"],"source_snapshots":sources}
    return raw, report

def register_runtime_preview(raw, report):
    """Materialize a separate packet in an isolated CI checkout, never deploy."""
    from html import escape
    index_path = CURRENT / "index.json"
    idx = read(index_path)
    packet = json.loads(raw)
    identifier = packet["id"]
    if any(x["id"] == identifier for x in idx["details"]):
        raise ValueError("Preview overlay already registered")
    primary = next(x for x in idx["details"] if x["id"] == "torshavn")
    if primary["bounds"] != packet["bounds"]:
        raise ValueError("Preview bounds differ from the existing water packet")
    filename = identifier + ".json"
    if (CURRENT / filename).exists():
        raise ValueError("Preview output already exists")
    source_page = CURRENT / "sources.html"
    page = source_page.read_text(encoding="utf-8")
    if page.count("</html>") != 1:
        raise ValueError("Unexpected source page")
    snapshots = "".join(
        "<li>" + escape(x["dataset"]) + " — downloaded " + escape(x["downloadedUtc"]) + "</li>"
        for x in packet["sources"]
    )
    credit = (
        "<h2>Official Faroese detail — preview</h2><p>" + escape(ATTRIBUTION) + "</p><ul>"
        + snapshots + "</ul><p><a href='" + escape(TERMS) + "'>Source terms</a> · "
        + "<a href='" + filename + "'>Separate official vector packet</a>. "
        + "Selected ordinary roads and buildings; not a complete inventory or navigation product.</p>\n"
    )
    descriptor = {
        "id": identifier, "entity_id": packet["entity_id"], "bounds": packet["bounds"],
        "features": len(packet["features"]), "overlay": "faroe-official-surface",
        "packet": {"file": filename, "bytes": report["bytes"], "sha256": report["sha256"]},
    }
    idx["details"].append(descriptor)
    (CURRENT / filename).write_bytes(raw)
    index_path.write_text(json.dumps(idx, ensure_ascii=False, allow_nan=False, separators=(",", ":"), sort_keys=True) + "\n", encoding="utf-8")
    source_page.write_text(page.replace("</html>", credit + "</html>"), encoding="utf-8")


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--runtime-preview", action="store_true", help="Register the candidate in an isolated test checkout only")
    a=p.parse_args()
    raw,report=build()
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/"torshavn-official-candidate.json").write_bytes(raw)
    (a.out/"receipt.json").write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    if a.runtime_preview:
        register_runtime_preview(raw, report)
    print(json.dumps(report,ensure_ascii=False,indent=2))
