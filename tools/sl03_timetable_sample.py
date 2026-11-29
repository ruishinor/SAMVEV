"""One bounded public timetable sample; acquisition only, not a graph compiler."""
import csv
import datetime as dt
import hashlib
import io
import json
import math
import pathlib
import sys
import urllib.request
import zipfile

MODE = sys.argv[1] if len(sys.argv) == 2 else "coach"
if MODE not in ("coach", "rail"): raise ValueError("unsupported sample mode")
URL = "https://storage.googleapis.com/marduk-production/outbound/gtfs/rb_" + ("vyx" if MODE == "coach" else "vyg") + "-aggregated-gtfs.zip"
PINNED_COACH_SHA = "e0fdc14b07c865f1becf3df7b8fb69126db6d839f9cab8d010cfb636a5df95b5"
DATE = "20261201"
MAX_DOWNLOAD = 64 * 1024**2
MAX_MEMBER = 128 * 1024**2
OUT = pathlib.Path(f"sl03-{MODE}-receipt.json")

def main():
    request = urllib.request.Request(URL, headers={"User-Agent": "NordicCiv-SL03/1.0"})
    with urllib.request.urlopen(request, timeout=45) as response:
        if not response.geturl().startswith("https://storage.googleapis.com/"):
            raise ValueError("unexpected download origin")
        raw = response.read(MAX_DOWNLOAD + 1)
        modified = response.headers.get("Last-Modified")
    if len(raw) > MAX_DOWNLOAD:
        raise ValueError("download exceeds bound")
    source_sha = hashlib.sha256(raw).hexdigest()
    if MODE == "coach" and source_sha != PINNED_COACH_SHA:
        raise ValueError("coach snapshot changed; do not mix source revisions")
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        names = archive.namelist()
        if len(names) != len(set(names)) or len(names) > 100 or sum(i.file_size for i in archive.infolist()) > 256 * 1024**2:
            raise ValueError("archive exceeds bounds or contains duplicate names")
        def rows(name, optional=False):
            if name not in names and optional:
                return
            info = archive.getinfo(name)
            if info.file_size > MAX_MEMBER:
                raise ValueError("member exceeds bound")
            with archive.open(info) as binary, io.TextIOWrapper(binary, encoding="utf-8-sig", newline="") as stream:
                yield from csv.DictReader(stream)
        agencies = {r["agency_id"]: r for r in rows("agency.txt")}
        def eligible_route(r):
            short = r.get("route_short_name", "").strip().upper()
            long = r.get("route_long_name", "").casefold()
            typ = int(r["route_type"])
            if MODE == "coach": return short in ("VY450", "450")
            return (typ == 2 or 100 <= typ < 200) and (short in ("F4", "61", "R61", "REG61", "REG 61") or ("oslo" in long and "bergen" in long))
        routes = {r["route_id"]: r for r in rows("routes.txt") if eligible_route(r)}
        weekday = dt.datetime.strptime(DATE, "%Y%m%d").strftime("%A").lower()
        calendar = [r for r in rows("calendar.txt", True) if r["start_date"] <= DATE <= r["end_date"]]
        exceptions = [r for r in rows("calendar_dates.txt", True) if r["date"] == DATE]
        services = {r["service_id"] for r in calendar if r[weekday] == "1"}
        for r in exceptions:
            if r["date"] == DATE:
                if r["exception_type"] == "1": services.add(r["service_id"])
                elif r["exception_type"] == "2": services.discard(r["service_id"])
        trips = {r["trip_id"]: r for r in rows("trips.txt") if r["route_id"] in routes and r["service_id"] in services}
        if len(trips) > 1000: raise ValueError("too many candidate trips")
        stops = {r["stop_id"]: r for r in rows("stops.txt")}
        patterns = {k: [] for k in trips}
        for r in rows("stop_times.txt"):
            if r["trip_id"] in patterns:
                pattern = patterns[r["trip_id"]]
                if len(pattern) >= 300: raise ValueError("stop sequence exceeds bound")
                s = stops[r["stop_id"]]
                pattern.append({"stop_id":r["stop_id"],"parent_station":s.get("parent_station"),"name":s["stop_name"],"lat":float(s["stop_lat"]),"lon":float(s["stop_lon"]),"sequence":int(r["stop_sequence"]),"arrival":r.get("arrival_time"),"departure":r.get("departure_time"),"pickup_type":r.get("pickup_type"),"drop_off_type":r.get("drop_off_type")})
        candidates = []
        for trip_id, pattern in patterns.items():
            pattern.sort(key=lambda s:s["sequence"])
            if len({s["sequence"] for s in pattern}) != len(pattern): raise ValueError("duplicate stop sequence")
            if not all(math.isfinite(s["lat"]) and math.isfinite(s["lon"]) and 55 <= s["lat"] <= 72 and 4 <= s["lon"] <= 32 for s in pattern): raise ValueError("stop outside expected geographic domain")
            names_ = [s["name"].casefold() for s in pattern]
            oslo = any("oslo bussterminal" in n for n in names_)
            bergen = any("bergen busstasjon" in n for n in names_)
            fagernes = any("fagernes" in n for n in names_)
            if MODE == "rail":
                oslo = any(n in ("oslo s", "oslo sentralstasjon") for n in names_)
                bergen = any(n in ("bergen", "bergen stasjon") for n in names_)
                if not (oslo and bergen and any(n in ("geilo", "geilo stasjon") for n in names_)): continue
            elif not ((oslo and bergen) or (fagernes and (oslo or bergen))): continue
            t = trips[trip_id]; route = routes[t["route_id"]]; agency = agencies.get(route.get("agency_id"),{})
            candidates.append({"trip_id":trip_id,"route_id":t["route_id"],"service_id":t["service_id"],"shape_id":t.get("shape_id") or None,"direction_id":t.get("direction_id"),"agency_id":route.get("agency_id"),"agency_name":agency.get("agency_name"),"agency_timezone":agency.get("agency_timezone"),"route_short_name":route.get("route_short_name"),"route_type":route.get("route_type"),"through_terminal_names_present":oslo and bergen,"stops":pattern})
        candidates.sort(key=lambda c:(not c["through_terminal_names_present"],c["trip_id"]))
        # Retain all dated candidate trips (including duplicate patterns at different times).
        # Reject oversized samples rather than silently dropping a direction or terminal.
        if len(candidates) > 24: raise ValueError("candidate sample exceeds bound; narrow deliberately")
        selected = candidates
        shapes={c["shape_id"]:[] for c in selected if c["shape_id"]}
        for r in rows("shapes.txt",True):
            if r["shape_id"] in shapes:
                points=shapes[r["shape_id"]]
                if len(points)>=20000: raise ValueError("shape exceeds point bound")
                lat,lon=float(r["shape_pt_lat"]),float(r["shape_pt_lon"])
                if not (math.isfinite(lat) and math.isfinite(lon) and 55<=lat<=72 and 4<=lon<=32): raise ValueError("shape outside expected geographic domain")
                points.append([int(r["shape_pt_sequence"]),lon,lat])
        for shape_id,points in shapes.items():
            points.sort(key=lambda p:p[0])
            if len({p[0] for p in points})!=len(points): raise ValueError("duplicate shape sequence")
        receipt={"schema_version":1,"kind":"unreviewed_scheduled_service_sample","source":URL,"licence":"NLOD","licence_url":"https://data.norge.no/nlod/no/2.0","attribution":"Entur AS; selected records extracted without coordinate modification","retrieved_utc":dt.datetime.now(dt.timezone.utc).isoformat(),"last_modified":modified,"source_bytes":len(raw),"source_sha256":source_sha,"service_date":"2026-12-01","candidate_count":len(candidates),"samples":selected,"shapes":shapes,"calendar":[r for r in calendar if r["service_id"] in {c["service_id"] for c in selected}],"calendar_dates":[r for r in exceptions if r["service_id"] in {c["service_id"] for c in selected}],"feed_info":list(rows("feed_info.txt",True)),"limitations":["Candidate selection by stop names only; native station crosswalk pending.","No verified transfer or through-service claim; inspect pickup/dropoff and calendar.","No independent geographic control-point validation or graph changes.","Empty shape means schematic fallback; shape is scheduled, not recorded."]}
        payload=json.dumps(receipt,ensure_ascii=False,sort_keys=True,indent=2)+"\n"
        if len(payload.encode()) > 8*1024**2: raise ValueError("receipt exceeds bound")
        OUT.write_text(payload,encoding="utf-8")
        print(json.dumps({"source_sha256":receipt["source_sha256"],"source_bytes":len(raw),"last_modified":modified,"service_date":receipt["service_date"],"candidate_count":len(candidates),"samples":[{"trip_id":c["trip_id"],"route_id":c["route_id"],"service_id":c["service_id"],"shape_id":c["shape_id"],"agency_timezone":c["agency_timezone"],"stops":len(c["stops"]),"first":c["stops"][0]["name"],"last":c["stops"][-1]["name"],"both_terminals":c["through_terminal_names_present"],"shape_points":len(shapes.get(c["shape_id"],[]))} for c in selected],"receipt_sha256":hashlib.sha256(payload.encode()).hexdigest()},ensure_ascii=False))
if __name__ == "__main__":
    main()
