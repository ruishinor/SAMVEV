"""D06 close-up source switching, geographic picks and failed-tile fallback."""
from pathlib import Path

from journeys_detailed_terrain import POSITION, ready, settle


OSLO = {"lon": 10.7522, "lat": 59.9139, "scale": 720}
LILLESTROM = {"lon": 11.0493, "lat": 59.9559, "scale": 720}
SOURCE_PICK = """([x,y,id]) => {
    const app = __app, hit = app.hitLayer(...app.cam.toScreenSurface(x,y));
    return hit?.layer === 'overture-buildings' &&
        hit.item.representation === 'mapped-footprint' &&
        hit.item.id === 'overture:building-area:' + id + ':0';
}"""


async def await_footprints(page, pilot):
    await page.wait_for_function("""pilot => {
        const stats = __app.terrain.overtureBuildingStats()[pilot];
        return stats.drawn > 0 && !stats.pending && !stats.failed &&
            !document.getElementById('terrain-overture-attribution').hidden;
    }""", arg=pilot, timeout=30000)


async def set_oslo_source(page, enabled):
    options = page.locator("#terrain-options")
    await options.evaluate("e=>e.open=true")
    await page.locator("#terrain-overture-oslo").set_checked(enabled)
    await options.evaluate("e=>e.open=false")


async def run(browser, url, ok, errors, out):
    ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, bypass_csp=True)
    await ctx.add_init_script("localStorage.setItem('nc-intro','1')")
    page = await ctx.new_page()
    page.on("pageerror", lambda e: errors.append("D06 Overture: " + str(e)))
    obs = {}
    name = "77 D06 Overture footprint positions, attribution, source selection and fallback"
    try:
        await page.goto(url.split("?")[0].rstrip("/") + "/?renderer=webgl&pitch=0")
        await ready(page)
        await page.locator("#terrain-options").evaluate("e=>e.open=true")
        await page.select_option("#terrain-place", "aurlandsvangen")
        await page.locator("#terrain-options").evaluate("e=>e.open=false")
        await settle(page)
        await await_footprints(page, "aurland")
        obs["aurland"] = await page.evaluate("() => __app.terrain.overtureBuildingStats().aurland")
        await page.screenshot(path=str(Path(out) / "d06-overture-aurlandsvangen.png"))

        await page.evaluate("() => __app.setPitch(30)")
        await page.evaluate(POSITION, OSLO)
        await settle(page)
        await page.wait_for_function("() => __app.terrain.buildingStats().drawn > 0")
        assert await page.evaluate("() => __app.terrain.overtureBuildingStats().oslo.active === 0")
        await set_oslo_source(page, True)
        await await_footprints(page, "oslo")
        obs["oslo"] = await page.evaluate("() => __app.terrain.overtureBuildingStats().oslo")
        # Interior points derived from the original R02 polygons in the LAEA frame.
        assert await page.evaluate(SOURCE_PICK, [598.152999567515, 1436.146666873975,
                                                "163dae3e-7408-4e0c-95ac-f05edd5d23a8"])
        await page.screenshot(path=str(Path(out) / "d06-overture-oslo.png"))

        tile_route = "**/terrain/buildings/overture/oslo-lillestrom/tiles/*.bin"
        await page.route(tile_route, lambda route: route.abort())
        await page.evaluate(POSITION, LILLESTROM)
        await settle(page)
        await page.wait_for_function("""() => {
            const oslo = __app.terrain.overtureBuildingStats().oslo;
            return oslo.failed > 0 && oslo.active === 0 && !oslo.pending &&
                __app.terrain.buildingStats().drawn > 0 &&
                document.getElementById('terrain-overture-attribution').hidden;
        }""", timeout=30000)
        await page.unroute(tile_route)
        await page.locator("#terrain-options").evaluate("e=>e.open=true")
        await page.click("#terrain-retry")
        await page.locator("#terrain-options").evaluate("e=>e.open=false")
        await await_footprints(page, "oslo")
        obs["lillestrom"] = await page.evaluate("() => __app.terrain.overtureBuildingStats().oslo")
        assert await page.evaluate(SOURCE_PICK, [615.154337834277, 1432.582942663578,
                                                "49ef133b-4e3c-4eaf-902d-cd84ba455ba0"])
        await page.screenshot(path=str(Path(out) / "d06-overture-lillestrom.png"))
        await page.mouse.click(720, 450)
        await page.wait_for_function("() => __app.state.selectedCity?.name === 'Lillestrøm'")
        await page.evaluate("() => __app.clearSelection()")

        await page.evaluate("() => __app.setPitch(24)")
        await page.evaluate(POSITION, {**LILLESTROM, "scale": 144})
        await settle(page)
        await await_footprints(page, "oslo")
        obs["lillestrom10km"] = await page.evaluate("""async () => {
            const a=__app, g=await import('./js/util/geo.js');
            const {x,y}=g.lonLatToMap(g.projectionFrom(a.w),11.037393,59.952218);
            return {buildings:a.terrain.overtureBuildingStats().oslo,
                bridge:a.terrain.transportHit(...a.cam.toScreenSurface(x,y))?.id,
                water:a.terrain.surfaceAt(x,y).waterType, width:a.cam.w/a.cam.scale};
        }""")
        await page.screenshot(path=str(Path(out) / "lillestrom-10km.png"))
        wide = obs.pop("lillestrom10km")
        assert wide["width"]==10 and wide["water"]=="river" and wide.get("bridge")=="nvdb:bridge:272390600:0", wide
        assert 0<wide["buildings"]["entries"]<=16 and wide["buildings"]["bytes"]<=64*1024*1024, wide
        await page.evaluate(POSITION, {**LILLESTROM, "scale": 130})
        await page.wait_for_function("""() => __app.terrain.overtureBuildingStats().oslo.active === 0 &&
            document.getElementById('terrain-overture-attribution').hidden""")
        await page.evaluate(POSITION, {**OSLO, "scale": 480})
        await page.wait_for_function("""() => __app.terrain.overtureBuildingStats().oslo.active === 0 &&
            __app.terrain.buildingStats().drawn > 0 &&
            document.getElementById('terrain-overture-attribution').hidden""")
        await set_oslo_source(page, False)
        ok(name, all(s["entries"] <= 4 and s["bytes"] <= 64 * 1024 * 1024 for s in obs.values()),
           {**obs,"lillestrom10km":wide})
    except Exception as exc:
        ok(name, False, {"observations": obs, "error": repr(exc)})
    finally:
        await ctx.close()
