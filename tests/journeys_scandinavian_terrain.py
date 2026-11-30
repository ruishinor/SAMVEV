"""Open 3D terrain from Canvas and compare the sources in selected pilot areas."""
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from journeys_detailed_terrain import POSITION, ready, settle


async def run(browser, url, ok, errors, out):
    context = await browser.new_context(viewport={"width": 390, "height": 844}, has_touch=True, bypass_csp=True)
    await context.add_init_script("localStorage.setItem('nc-intro','1')")
    page = await context.new_page()
    page.on("pageerror", lambda error: errors.append("Scandinavian terrain: " + str(error)))
    try:
        await page.goto(url.split("?")[0])
        await page.wait_for_function("window.__app && !document.getElementById('opening')")
        await page.evaluate("__app.flyTo(1013.9504, 1505.8907, 5, 0)")
        await page.evaluate("__app.hash.flush()")
        original = parse_qs(urlparse(page.url).fragment)
        entry = page.get_by_role("link", name="Try 3D terrain")
        await entry.focus()
        await entry.press("Enter")
        await ready(page)
        assert parse_qs(urlparse(page.url).fragment)["at"] == original["at"]
        assert parse_qs(urlparse(page.url).query)["renderer"] == ["webgl"]
        await page.locator("#terrain-options summary").click()
        places = [
            ("stockholm-nacka", [1013.9504, 1505.8907], [18.087, 59.3266], [18.10, 59.323], 50),
            ("bergen", [304.0979, 1350.8741], [5.315, 60.399], [5.3221, 60.393], 50),
            ("eidfjord", [400.7599, 1355.7820], [7.07323793, 60.46972853], [7.07409936, 60.46697878], 50),
            ("alesund", [381.1977, 1127.5779], [6.15545535, 62.47389046], [6.15894082, 62.47402255], 50),
            ("mons-klint", [677.4852, 1991.3890], [12.557, 54.967], [12.5346, 54.9667], 10),
        ]
        for place, center, wet, dry, code in places:
            await page.locator("#terrain-place").select_option(place)
            await page.wait_for_function("""([x,y]) => {
                const a=__app, c=a.cam, v=a.visibleArea(), point=c.toWorld((v.x0+v.x1)/2,(v.y0+v.y1)/2);
                return !c.flight && Math.abs(c.w/c.scale-8)<.01 && Math.hypot(point[0]-x,point[1]-y)<.04;
            }""", arg=center)
            await settle(page)
            await page.wait_for_function("window.__app.terrain.stats().worldCoverWaterBytes > 0")
            points = [wet, dry]
            typed_water = place in ("bergen", "eidfjord", "alesund")
            if typed_water:
                await page.wait_for_function("() => __app.terrain.stats().waterTiles.active > 0 && !__app.terrain.stats().waterTiles.pending")
            if place == "bergen":
                points.append([5.2799587155, 60.4089841267])
            if place == "eidfjord":
                points.append([7.0929079, 60.45754459])
            if place == "alesund":
                points.append([6.13496664, 62.48805908])
            samples = await page.evaluate("""async points => {
                const {lonLatToMap, projectionFrom} = await import('./js/util/geo.js');
                return points.map(ll => {
                    const a=__app, q=lonLatToMap(projectionFrom(a.w), ...ll);
                    return a.terrain.surfaceAt(q.x,q.y);
                });
            }""", points)
            water, land = samples[:2]
            expected_source, expected_type = ("kartverket-n50", "sea") if typed_water else ("esa-worldcover", "water")
            assert water["waterType"] == expected_type and water["coverObservation"]["code"] == 80, samples
            assert water["classificationSource"] == expected_source and water["coverage"] > 0, samples
            assert land["kind"] == "land" and land["landCover"]["code"] == code and land["coverage"] > 0, samples
            if place in ("bergen", "alesund"):
                uncovered = samples[2]
                assert uncovered["classificationSource"] == "esa-worldcover" and uncovered["waterType"] == "water", samples
            if place == "eidfjord":
                lake = samples[2]
                assert lake["classificationSource"] == "kartverket-n50" and lake["waterType"] == "lake", samples
        await page.locator("#terrain-options summary").click()
        await page.screenshot(path=str(Path(out) / "d10-mons-klint-phone.png"))
        await page.evaluate(POSITION, {"lon": 17.60, "lat": 59.30, "scale": 120})
        await page.wait_for_function("""() => {
            const s=__app.terrain.stats();
            return s.tiles.widthKm < 4 && s.landCoverTiles.active === 0 && s.worldCoverWaterBytes === 0;
        }""")
        assert await page.evaluate("""() => {
            const a=__app, c=a.cam;
            const sample=a.terrain.surfaceAt(...c.toWorld(c.w/2,c.h/2));
            return sample.coverage === 0 && sample.coverObservation === null;
        }""")
        await page.locator("#terrain-options summary").click()
        await page.locator("#terrain-pitch").press("ArrowRight")
        assert await page.evaluate("__app.cam.pitch > 0")
        await page.get_by_role("link", name="Standard map", exact=True).click()
        await page.wait_for_function("window.__app && !document.getElementById('opening') && __app.cam.pitch === 0")
        assert parse_qs(urlparse(page.url).query)["renderer"] == ["canvas"]
        assert "pitch" not in parse_qs(urlparse(page.url).fragment)
        ok("85 Scandinavian terrain is reachable from Canvas and keeps source classes, fallback and renderer links", True)
    except Exception as error:
        ok("85 Scandinavian terrain is reachable from Canvas and keeps source classes, fallback and renderer links", False, repr(error))
    finally:
        await context.close()
