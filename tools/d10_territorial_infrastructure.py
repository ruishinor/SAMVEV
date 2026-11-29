"""Bounded, independently attempted North Atlantic OSM detail acquisition.

Reuse R02 selected-feature staging and its geographic clipping. The two Faroese
settlement pilots precede Nuuk, Longyearbyen and Jan Mayen. Results are not a
territory-wide inventory, surveyed coastline, routing graph or runtime release.
"""
import argparse
import json
import math
from pathlib import Path

from d05_landcover import ROOT, PROJ, save_json
from r02_geographic_detail import osm_stage

PILOTS = [
    ("faroe-torshavn", "territory:FO", "Tórshavn"),
    ("faroe-klaksvik", "territory:FO", "Klaksvík"),
    ("greenland-nuuk", "territory:GL", "Nuuk"),
    ("svalbard-longyearbyen", "territory:NO-SV", "Longyearbyen"),
    ("jan-mayen", "territory:NO-JM", None),
]
SPAN = 3.84


def prepare(out, selected=None, narrow=False):
    overview = json.loads((ROOT / "data/prepared/d10/north-atlantic-overview.json").read_text(encoding="utf-8"))
    if any(overview["projection"][k] != PROJ[k] for k in ("proj4", "x0_km", "y1_km")):
        raise ValueError("R02 and D10 projections differ")
    report = {"status": "bounded_staging_only", "pilots": [],
              "coverage": "Two Faroe Islands settlements, Nuuk, Longyearbyen and the generalized Jan Mayen extent. OSM coverage varies by class and location; no complete inventory or ferry relation assembly."}
    if narrow:
        report["coverage"] = "Four 3.84 km settlement pilots with separate water and infrastructure requests; no Jan Mayen reacquisition, ferry relation assembly or complete coast polygons."
    for rid, eid, name in PILOTS:
        if selected and rid not in selected:
            continue
        if narrow and not name:
            continue  # Jan Mayen is already acquired; retain its prior source packet.
        if name:
            place = next(p for p in overview["places"] if p["entity_id"] == eid and p["name"] == name)
            x, y = place["xy"]
            left = (math.floor(x / SPAN) - (0 if narrow else 1)) * SPAN
            top = (math.floor(y / SPAN) - (0 if narrow else 1)) * SPAN
            size = SPAN if narrow else 3 * SPAN
            extent = [left, top, left + size, top + size]
            anchor = {"name": name, "place_id": place["id"]}
        else:
            extent = next(p["bbox"] for p in overview["land"] if p["entity_id"] == eid)
            anchor = {"method": "generalized territory extent"}
        for group in (("water", "settlement") if narrow else (None,)):
            key = f"{rid}-{group}" if group else rid
            region = {"id": key, "bounds": extent}
            row = {"id": key, "entity_id": eid, "bounds_map_km": extent, "anchor": anchor, "feature_group": group}
            report["pilots"].append(row)
            try:
                osm_stage(pilot=key, region=region, output_root=out, extended=True, feature_group=group)
                result = json.loads((out / "osm" / key / "validation.json").read_text(encoding="utf-8"))
                row.update(status="prepared", validation=result)
            except Exception as exc:
                row.update(status="unavailable", error=str(exc)[:500])
            save_json(out / "manifest.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    if not any(p["status"] == "prepared" for p in report["pilots"]):
        raise RuntimeError("No pilot geometry prepared; see manifest")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--pilot", action="append", choices=[r[0] for r in PILOTS])
    p.add_argument("--narrow", action="store_true", help="Retry the four previously unavailable settlement pilots with split 3.84 km requests")
    a = p.parse_args()
    prepare(a.out, a.pilot, a.narrow)
