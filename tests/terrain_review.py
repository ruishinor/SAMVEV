"""Fixed geographical views and warm render measurements. No source downloads.

python tests/terrain_review.py URL OUT [--baseline | --composition | --surface] [--case lillestrom] [--profile]
"""
import argparse
import asyncio
from collections import Counter
import json
import math
import os
import platform
import statistics
import time
from pathlib import Path

from playwright.async_api import async_playwright

CASES = json.loads(Path(__file__).with_name("terrain_cases.json").read_text(encoding="utf-8"))


async def profile_pan(page, context):
    """Sample the main thread during a 10-second drag through the same part of the map."""
    session = await context.new_cdp_session(page)
    await session.send("Profiler.enable")
    await session.send("Profiler.start")
    await page.evaluate("""() => {
        window.__panTimes = [];
        const start = performance.now();
        function frame(now) {
            __panTimes.push(now);
            if (now - start < 10000) requestAnimationFrame(frame);
        }
        requestAnimationFrame(frame);
    }""")
    await page.mouse.move(720, 530)
    await page.mouse.down()
    start = time.monotonic()
    for i in range(1, 121):
        # Two traversals through the static-map cache boundary and back to the start.
        await asyncio.sleep(max(0, start + 10 * i / 120 - time.monotonic()))
        await page.mouse.move(720 + 370 * math.sin(i * math.tau / 60), 530)
    await page.mouse.up()
    profile = (await session.send("Profiler.stop"))["profile"]
    await session.detach()
    nodes = {n["id"]: n["callFrame"] for n in profile["nodes"]}
    counts = Counter()
    for node, delta in zip(profile.get("samples", []), profile.get("timeDeltas", [])):
        frame = nodes[node]
        label = f"{frame['functionName'] or '(anonymous)'} · {frame['url'].split('/')[-1]}:{frame['lineNumber'] + 1}"
        counts[label] += delta / 1000
    intervals = await page.evaluate("() => __panTimes.slice(1).map((t,i) => t - __panTimes[i])")
    return {"intervalsMs": intervals, "profileSelfMs": dict(counts.most_common(15))}


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url")
    parser.add_argument("out", type=Path)
    parser.add_argument("--baseline", action="store_true")
    parser.add_argument("--composition", action="store_true")
    parser.add_argument("--surface", action="store_true")
    parser.add_argument("--case", choices=[c["id"] for c in CASES] + ["bergen", "eidfjord", "alesund"])
    parser.add_argument("--profile", action="store_true")
    parser.add_argument("--overture", action="store_true")
    args = parser.parse_args()
    url, out = args.url, args.out
    out.mkdir(parents=True, exist_ok=True)
    baseline, composition, surface = args.baseline, args.composition, args.surface
    results = {"platform": platform.platform(), "viewport": [1440, 900], "baseline": baseline, "cases": []}
    async with async_playwright() as p:
        browser = await p.chromium.launch(executable_path=os.environ.get("NORDICCIV_CHROME"),
            args=["--no-sandbox", "--enable-unsafe-swiftshader"])
        results["browser"] = browser.version
        ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, bypass_csp=True)
        await ctx.add_init_script("localStorage.setItem('nc-intro','1')")
        page = await ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        await page.goto(url.rstrip("/") + "/?renderer=webgl&pitch=24")
        await page.wait_for_function("() => window.__app?.terrain?.stats()?.available", timeout=60000)
        await page.wait_for_function("() => !document.getElementById('opening')", timeout=60000)
        if args.overture:
            await page.locator("#terrain-options").evaluate("e=>e.open=true")
            await page.locator("#terrain-overture-oslo").set_checked(True)
            await page.locator("#terrain-options").evaluate("e=>e.open=false")
        if args.profile:
            results["webglRenderer"] = await page.evaluate("""() => {
                const gl=document.createElement('canvas').getContext('webgl2');
                const ext=gl?.getExtension('WEBGL_debug_renderer_info');
                const name=ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : null;
                gl?.getExtension('WEBGL_lose_context')?.loseContext();
                return name;
            }""")
        if surface:
            await page.wait_for_function("() => window.__app?.extensions", timeout=60000)
        await page.wait_for_timeout(1500)
        cases = CASES + [{"id": "bergen", "name": "Bergen outside the pilots", "lon": 5.32, "lat": 60.39}] if composition or args.case == "bergen" else CASES
        if args.case == "eidfjord":
            cases = [{"id": "eidfjord", "name": "Eidfjord", "lon": 7.074, "lat": 60.467}]
        if args.case == "alesund":
            cases = [{"id": "alesund", "name": "Ålesund", "lon": 6.159, "lat": 62.474}]
        if args.case:
            cases = [case for case in cases if case["id"] == args.case]
        for case in cases:
            if surface:
                scales = [144, 720]
            elif composition:
                widths = [10] if case["id"] == "bergen" else [30, 10, 2]
                if case["id"] == "oslo":
                    widths = [100, *widths]
                scales = [1440 / width for width in widths]
            else:
                scales = [48] if baseline else [48, 720]
            for scale in scales:
                await page.evaluate("() => performance.clearResourceTimings()")
                await page.evaluate("""async ({lon, lat, scale}) => {
                    const a = __app, g = await import('./js/util/geo.js');
                    const q = g.lonLatToMap(g.projectionFrom(a.w), lon, lat);
                    a.cam.stop(); a.clearSelection(); a.setLens(null); a.cam.scale = scale;
                    [a.cam.x, a.cam.y] = a.cam.centerAt(q.x, q.y, a.cam.w/2, a.cam.h/2);
                    a.invalidate(); window.__reviewPoint = q;
                }""", {**case, "scale": scale})
                await page.wait_for_timeout(1800)
                if not baseline:
                    await page.wait_for_function("""() => {
                        const t=__app.terrain.stats().tiles, width=__app.cam.w/__app.cam.scale;
                        return t && Math.abs(t.widthKm-width)<0.05;
                    }""", timeout=30000)
                    await page.wait_for_function("""() => {
                        const t = __app.terrain.stats();
                        const terrain = __app.terrain;
                        return !t.tiles?.pending && !t.waterTiles?.pending && !t.landCoverTiles?.pending &&
                            !terrain.overtureBuildingStats?.()?.oslo.pending &&
                            Object.values(terrain.transportStats?.() ?? {}).every(s => !s.pending);
                    }""", timeout=30000)
                    # Loading changes the sampled surface. Keep the geographical target at the centre.
                    await page.evaluate("""() => { const a=__app, q=__reviewPoint;
                        [a.cam.x,a.cam.y]=a.cam.centerAt(q.x,q.y,a.cam.w/2,a.cam.h/2); a.invalidate(); }""")
                    await page.wait_for_timeout(700)
                name = f"{case['id']}-{1440 / scale:g}km" if composition or surface else f"{case['id']}-{scale}"
                await page.screenshot(path=str(out / (name + ".png")))
                samples = []
                for _ in range(5):
                    samples.append(await page.evaluate("""async () => { const t=performance.now(); __app.invalidate();
                        await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
                        return {paint:performance.now()-t, static:__app.stats().staticLast, frame:__app.stats().frameLast}; }"""))
                detail = await page.evaluate("""() => ({terrain:__app.terrain.stats(), perf:__perf(), appStats:__app.stats(),
                    buildings:__app.terrain.buildingStats?.(), overture:__app.terrain.overtureBuildingStats?.(),
                    transport:__app.terrain.transportStats?.(),
                    camera:{x:__app.cam.x,y:__app.cam.y,scale:__app.cam.scale,pitch:__app.cam.pitch,widthKm:__app.cam.w/__app.cam.scale},
                    heapBytes:performance.memory?.usedJSHeapSize ?? null,
                    terrainRequests:performance.getEntriesByType('resource').filter(e => new URL(e.name).pathname.includes('/terrain/')).map(e => ({
                        path:new URL(e.name).pathname, transferBytes:e.transferSize, bodyBytes:e.encodedBodySize,
                        durationMs:e.duration,
                    }))})""")
                if args.profile:
                    detail["drag"] = await profile_pan(page, ctx)
                elif surface:
                    detail["panFrameIntervalsMs"] = await page.evaluate("""async () => {
                        const a = __app, times = [], start = performance.now();
                        a.cam.flyTo(a.cam.x + 0.45, a.cam.y, a.cam.scale, 1000);
                        a.invalidate();
                        await new Promise(done => {
                            function frame(now) {
                                times.push(now);
                                if (now - start < 1150) requestAnimationFrame(frame);
                                else done();
                            }
                            requestAnimationFrame(frame);
                        });
                        return times.slice(1).map((now, i) => now - times[i]);
                    }""")
                results["cases"].append({**case, "id": name, "samples": samples,
                    "paintMedianMs": statistics.median(x["paint"] for x in samples), **detail})
                print(name, round(results["cases"][-1]["paintMedianMs"], 1), flush=True)
        results["errors"] = errors
        (out / "measurements.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        await browser.close()
        if errors:
            raise RuntimeError(errors)


if __name__ == "__main__":
    asyncio.run(main())
