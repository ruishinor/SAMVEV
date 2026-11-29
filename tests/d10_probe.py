"""Measure the terrain view on a local static server. Writes JSON to stdout."""
import functools
import http.server
import json
import os
import statistics
import sys
import threading
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


class Handler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_):
        pass


def main():
    with http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Handler, directory=ROOT / "web")) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        url = f"http://127.0.0.1:{server.server_port}/"
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.environ.get("NORDICCIV_CHROME"),
                                        args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
            result = {"browser": browser.version, "viewport": [1440, 900], "startup": {}, "views": []}
            for mode in ("canvas", "webgl"):
                ctx = browser.new_context(viewport={"width": 1440, "height": 900}, bypass_csp=True)
                ctx.add_init_script("localStorage.setItem('nc-intro','1')")
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda e: errors.append(str(e)))
                page.goto(url + f"?renderer={mode}")
                page.wait_for_function("window.__app && !document.getElementById('opening')", timeout=45000)
                result["startup"][mode] = page.evaluate("""() => ({
                    readyMs: Math.round(performance.now()),
                    detailRequests: performance.getEntriesByType('resource').filter(e => e.name.includes('/terrain/')).length
                })""")
                if mode == "canvas":
                    ctx.close()
                    continue
                assert page.evaluate("__app.terrain.stats().available")
                existing = [("Oslo", 10.7522, 59.9139), ("Aurland", 7.236, 60.909), ("Herning", 8.973, 56.139)]
                expanded = [("Stockholm–Nacka", 18.13, 59.32), ("Bergen", 5.3221, 60.393), ("Møns Klint", 12.5346, 54.9667)]
                places = existing if "--baseline" in sys.argv else expanded + existing
                for name, lon, lat in places:
                    for width in (100, 30, 10, 2):
                        page.evaluate("performance.clearResourceTimings()")
                        center = page.evaluate("""async ([lon,lat,width]) => {
                            const {lonLatToMap,projectionFrom} = await import('./js/util/geo.js');
                            const a=__app, q=lonLatToMap(projectionFrom(a.w), lon, lat), c=a.cam;
                            a.setLens(null); c.stop(); c.scale=c.clampScale(c.w/width);
                            [c.x,c.y]=c.centerAt(q.x,q.y,c.w/2,c.h/2); a.invalidate();
                            return [c.x,c.y];
                        }""", [lon, lat, width])
                        newPilot = (name, lon, lat) in expanded
                        page.wait_for_function("""([width, center, water]) => {
                            const s=__app.terrain.stats(), t=s.tiles;
                            return t?.centerKm && Math.hypot(t.centerKm[0]-center[0], t.centerKm[1]-center[1])<.05 &&
                                   Math.abs(t.widthKm-width)<0.1 && s.detailVertices > 0 && (!water || s.worldCoverWaterBytes>0) &&
                                   !t.pending && !s.landCoverTiles.pending && !s.waterTiles.pending;
                        }""", arg=[width, center, newPilot and width <= 10], timeout=30000)
                        view = page.evaluate("""async () => {
                            const a=__app, c=a.cam, s=a.terrain.stats();
                            const center=a.terrain.surfaceAt(...c.toWorld(c.w/2,c.h/2));
                            const p=c.toScreenSurface(...c.toWorld(c.w*.55,c.h*.55));
                            const resources=performance.getEntriesByType('resource').filter(e=>e.name.includes('/terrain/'));
                            const redraw=[];
                            for(let i=0;i<5;i++){
                              const start=performance.now(); a.invalidate();
                              await new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)));
                              redraw.push(performance.now()-start);
                            }
                            return {lod:s.tiles.physicalLod,spacing:s.tiles.spacingM,coverage:center.coverage,
                                classCode:center.coverObservation?.code, errorPx:Math.hypot(p[0]-c.w*.55,p[1]-c.h*.55),
                                elevationBytes:s.tiles.bytes, coverBytes:s.landCoverTiles.bytes, vertices:s.detailVertices,
                                meshBytes:s.detailBytes, meshBuildMs:s.meshBuildMs, waterAtlasBytes:s.worldCoverWaterBytes,
                                gpuMs:s.gpuMedianMs, compositionMs:s.canvasCompositionMedianMs,
                                waterActive:s.waterTiles.active, coverActive:s.landCoverTiles.active,
                                requests:resources.length, bodyBytes:resources.reduce((n,r)=>n+r.encodedBodySize,0),
                                transferBytes:resources.reduce((n,r)=>n+r.transferSize,0), redraw};
                        }""")
                        view["medianRedrawMs"] = round(statistics.median(view.pop("redraw")), 1)
                        result["views"].append(dict(place=name, widthKm=width, **view))
                        if newPilot:
                            assert view["coverage"] > 0 and view["errorPx"] < .1, view
                            assert view["spacing"] == {100: 480, 30: 120, 10: 30, 2: 30}[width], view
                            assert bool(view["coverActive"]) == (width <= 10), view
                            assert not view["waterActive"], view
                            if "--captures" in sys.argv and width in (10, 2):
                                out = ROOT / "tests/results"
                                out.mkdir(parents=True, exist_ok=True)
                                page.screenshot(path=out / f"d10-{name}-{width}km.png")
                assert not errors, errors
                ctx.close()
            print(json.dumps(result, ensure_ascii=True, indent=2), flush=True)


if __name__ == "__main__":
    main()
