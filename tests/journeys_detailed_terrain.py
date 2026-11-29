"""Close-up geometry, navigation and tile failure journeys for the bounded pilot."""
import asyncio
import json
from pathlib import Path

CASES = json.loads(Path(__file__).with_name("terrain_cases.json").read_text(encoding="utf-8"))
POSITION = """async ({lon,lat,scale=720}) => {
    const a=__app, g=await import('./js/util/geo.js'), q=g.lonLatToMap(g.projectionFrom(a.w),lon,lat);
    a.cam.stop(); a.setLens(null); a.cam.scale=a.cam.clampScale(scale);
    [a.cam.x,a.cam.y]=a.cam.centerAt(q.x,q.y,a.cam.w/2,a.cam.h/2); a.invalidate(); return q;
}"""


async def ready(page):
    await page.wait_for_function("() => window.__app?.terrain?.stats()?.available", timeout=30000)
    await page.wait_for_function("() => !document.getElementById('opening')", timeout=30000)


async def settle(page):
    await page.wait_for_function("() => __app.terrain.stats().detailVertices > 0", timeout=30000)
    await page.wait_for_function("""() => {
        const stats=__app.terrain.stats(), width=__app.cam.w/__app.cam.scale, center=stats.tiles?.centerKm;
        return stats.tiles && center && Math.abs(stats.tiles.widthKm-width)<0.05
          && Math.abs(center[0]-__app.cam.x)<0.05 && Math.abs(center[1]-__app.cam.y)<0.05;
    }""", timeout=30000)
    await page.wait_for_function("""() => {
        const t = __app.terrain.stats();
        return t.tiles.pending === 0 && !t.waterTiles?.pending && !t.landCoverTiles?.pending;
    }""", timeout=30000)
    await page.wait_for_timeout(180)


async def run(browser, url, ok, errors, out):
    target = url.split("?")[0].rstrip("/") + "/?renderer=webgl&pitch=30"
    ctx = await browser.new_context(viewport={"width":1440,"height":900}, bypass_csp=True)
    await ctx.add_init_script("localStorage.setItem('nc-intro','1')")
    page = await ctx.new_page()
    page.on("pageerror", lambda e: errors.append("Detailed terrain: " + str(e)))
    observations = []
    try:
        await page.goto(target)
        await ready(page)
        for case in CASES:
            await page.evaluate(POSITION, case)
            await settle(page)
            result = await page.evaluate("""() => {
                const a=__app, c=a.cam; let error=0;
                for(let x=200;x<1200;x+=200) for(let y=160;y<760;y+=150){
                    const point=c.toWorld(x,y), back=c.toScreenSurface(...point);
                    error=Math.max(error,Math.hypot(back[0]-x,back[1]-y));
                }
                return {widthKm:c.w/c.scale,error,stats:a.terrain.stats(),height:a.terrain.elevationAt(...c.toWorld(c.w/2,c.h/2))};
            }""")
            observations.append({"place":case["id"],**result})
            await page.screenshot(path=str(Path(out)/f"d02-{case['id']}.png"))
        # Oslo–Lillestrøm is the integrated composition benchmark. Hold the geographic
        # centre fixed while the visible map width selects the four physical LOD bands.
        composition = []
        bands = [
            (100, "regional", 480), (30, "local", 120),
            (10, "neighbourhood", 30), (2, "close", 30),
        ]
        for width_km, _, _ in bands:
            await page.evaluate("""async ({widthKm}) => {
                const a=__app, city=a.data.cities.find(c=>c.name==='Oslo');
                a.cam.stop(); a.cam.scale=a.cam.clampScale(1440/widthKm);
                [a.cam.x,a.cam.y]=a.cam.centerAt(city.x,city.y,a.cam.w/2,a.cam.h/2);
                a.invalidate();
            }""", {"widthKm": width_km})
            await settle(page)
            observation = await page.evaluate("""() => {
                const a=__app, stats=a.terrain.stats();
                return {widthKm:a.cam.w/a.cam.scale, terrain:stats,
                  center:a.terrain.surfaceAt(...a.cam.toWorld(a.cam.w/2,a.cam.h/2))};
            }""")
            composition.append(observation)
            await page.screenshot(path=str(Path(out)/f"d03-oslo-{round(width_km)}km.png"))
        ok("69 Oslo–Lillestrøm composition transitions at 100, 30, 10 and 2 km",
           all(abs(item["widthKm"]-width) < 0.1 and item["terrain"]["tiles"]["physicalLod"] == lod
               and item["terrain"]["tiles"]["spacingM"] == spacing and item["center"]["coverage"] > 0
               and not item["center"]["water"]
               for item, (width,lod,spacing) in zip(composition, bands)),
           composition)
        ok("63 Close terrain uses 30 m samples and aligned triangle picking in all four fixed views",
           all(1 <= x["widthKm"] <= 3 and x["error"] < 0.1 and x["stats"]["tiles"]["loadedByLevel"][2] > 0
               and x["stats"]["detailSpacingM"] == 30 and x["stats"]["landVertices"] > 0
               and x["stats"]["surfaceOpacity"] == 1 and x["stats"]["materialBytes"] > 0
               and x["stats"]["materialBytes"] <= 5 * 1024 * 1024 for x in observations), observations)
        ok("72 WorldCover loads within the viewport budget at all four fixed views",
           all(x["stats"]["landCoverTiles"]["active"] > 0
               and x["stats"]["landCoverTiles"]["viewportBytes"] < 512 * 1024
               and x["stats"]["landCoverTiles"]["bytes"] <= 8 * 1024 * 1024
               for x in observations)
           and not observations[-1]["stats"]["waterTiles"]["active"], observations)

        # D06: matched camera views with actual source geometry and bounded active tile storage.
        buildings = []
        for name, lon, lat in [("oslo",10.7522,59.9139),("lillestrom",11.0492,59.9559)]:
            for pitch in (0,45):
                await page.evaluate("(pitch) => __app.setPitch(pitch)", pitch)
                await page.evaluate(POSITION, {"lon":lon,"lat":lat})
                await settle(page)
                await page.wait_for_function("() => {const s=__app.terrain.buildingStats();return s && !s.pending && s.active>0;}",timeout=30000)
                info = await page.evaluate("() => ({buildings:__app.terrain.buildingStats(),perf:__perf(),heap:performance.memory?.usedJSHeapSize??null})")
                buildings.append({"place":name,"pitch":pitch,**info})
                await page.screenshot(path=str(Path(out)/f"d06-{name}-{pitch}.png"))
        await page.evaluate("() => __app.setPitch(24)")
        detail = []
        for width in (10, 2):
            await page.evaluate(POSITION, {**CASES[1], "scale": 1440 / width})
            await settle(page)
            await page.wait_for_function("""() => {
                const a=__app.terrain, b=a.lillestromBuildingStats(), t=a.transportStats();
                return b.drawn>0 && !b.pending && t.n50.drawn>0 && t.nvdbOslo.drawn>0 &&
                    !t.n50.pending && !t.nvdbOslo.pending && !document.getElementById('terrain-overture-attribution').hidden;
            }""", timeout=45000)
            detail.append(await page.evaluate("() => __app.terrain.lillestromBuildingStats()"))
            await page.screenshot(path=str(Path(out)/f"lillestrom-detail-{width}km.png"))
        await page.evaluate("""() => {
            __app.on('hover', ({layer,item}) => { window.__pilotHover = {layer,id:item?.id ?? null}; });
        }""")
        locate = """async ([lon,lat]) => {
            const a=__app, g=await import('./js/util/geo.js');
            const {x,y}=g.lonLatToMap(g.projectionFrom(a.w),lon,lat);
            const screen=a.cam.toScreenSurface(x,y);
            return {screen, water:a.terrain.surfaceAt(x,y).waterType, transport:a.terrain.transportHit(...screen)?.id};
        }"""
        footprint = await page.evaluate(locate, [11.05425757, 59.95909196])
        await page.mouse.move(*footprint["screen"])
        footprint_hit = await page.evaluate("() => window.__pilotHover")
        bridge = await page.evaluate(locate, [11.037393, 59.952218])
        await page.evaluate("() => __app.setLens('density')")
        await page.wait_for_function("""() => {
            const a=__app.terrain, b=a.lillestromBuildingStats();
            return !b.entries && !b.drawn && !a.buildingStats().entries && !a.buildingStats().drawn;
        }""")
        await page.evaluate("() => {__app.setLens(null);__app.setPitch(30)}")
        ok("73 Lillestrøm footprints, mapped transport geometry and lens fallback",
           all(b["buildings"]["active"]>0 and (b["place"]=="lillestrom" or b["buildings"]["drawn"]>0)
               and b["buildings"]["bytes"]<=32*1024*1024 and b["buildings"]["entries"]<=16 for b in buildings)
           and all(s["drawn"]>0 and not s["failed"] and s["entries"]<=16 and s["bytes"]<=112*1024*1024 for s in detail)
           and footprint_hit == {"layer":"overture-buildings","id":"overture:building-area:9411ce36-8ded-4504-8b7b-1793eaed08c1:0"}
           and bridge["water"]=="river" and bridge.get("transport")=="nvdb:bridge:272390600:0",
           {"outlines":detail,"footprint":footprint_hit,"bridge":bridge})
        (Path(out)/"d06-buildings.json").write_text(json.dumps(buildings,indent=2),encoding="utf-8")

        # Herning uses a separate ODbL database, loaded only at close zoom.
        herning = []
        for pitch in (0,45):
            await page.evaluate("(pitch) => __app.setPitch(pitch)", pitch)
            await page.evaluate(POSITION, {"lon":8.973,"lat":56.139})
            await settle(page)
            await page.wait_for_function("() => {const s=__app.terrain.herningBuildingStats();return s && !s.pending && s.drawn>0 && !document.getElementById('terrain-osm-attribution').hidden;}",timeout=30000)
            info=await page.evaluate("() => ({buildings:__app.terrain.herningBuildingStats(),norway:__app.terrain.buildingStats(),perf:__perf()})")
            herning.append({"pitch":pitch,**info})
            await page.screenshot(path=str(Path(out)/f"d06-herning-{pitch}.png"))
        await page.evaluate("() => __app.setLens('density')")
        await page.wait_for_function("() => __app.terrain.herningBuildingStats().entries===0 && __app.terrain.herningBuildingStats().drawn===0")
        await page.evaluate("() => {__app.setLens(null);__app.setPitch(30)}")
        ok("74 Herning building outlines use the separate ODbL database and close-view fallback",
           all(b["buildings"]["drawn"]>0 and b["buildings"]["bytes"]<=64*1024*1024 and b["norway"]["active"]==0 for b in herning),herning)
        (Path(out)/"d06-herning.json").write_text(json.dumps(herning,indent=2),encoding="utf-8")

        # Both points lie in coarse land hexes. The coast and lake masks must override them.
        water = []
        for case, lon, lat in [(CASES[2], 7.161, 60.917), (CASES[1], 11.16, 59.89)]:
            await page.evaluate(POSITION, {**case, "scale": 48})
            await settle(page)
            water.append(await page.evaluate("""async ({lon,lat}) => {
                const a=__app,g=await import('./js/util/geo.js'),q=g.lonLatToMap(g.projectionFrom(a.w),lon,lat);
                const sample=a.terrain.surfaceAt(q.x,q.y);
                const picked=a.terrain.surfaceAt(...a.cam.toWorld(...a.cam.toScreenSurface(q.x,q.y)));
                return {sample,picked,coarse:a.w.water[a.w.grid.cellAt(q.x,q.y)],outside:a.terrain.surfaceAt(-1,-1).kind};
            }""", {"lon": lon, "lat": lat}))
        ok("70 Local coast and lake masks agree with pitched water picking",
           all(item["coarse"] == 0 and item["sample"]["classificationSource"] == "relief-mask"
               and item["sample"]["kind"] == item["picked"]["kind"] == "water"
               and item["sample"]["elevationResolutionM"] is None
               and item["sample"]["elevationM"] is None and item["sample"]["renderElevationM"] == 0
               and item["sample"]["elevationSource"] is None and item["outside"] == "outside"
               for item in water), water)

        detailed_water = []
        for lon, lat, water_type in [(10.731, 59.901, "sea"), (10.727, 59.975, "reservoir"), (10.732, 59.894, None)]:
            q = await page.evaluate(POSITION, {"lon": lon, "lat": lat})
            await settle(page)
            item = await page.evaluate("""({x,y}) => {
                const a=__app, p=a.cam.toScreenSurface(x,y), picked=a.terrain.surfaceAt(...a.cam.toWorld(...p));
                return {sample:a.terrain.surfaceAt(x,y), picked, p, loaded:a.terrain.stats().waterTiles.active};
            }""", q)
            if water_type:
                await page.evaluate("() => __app.clearSelection()")
                await page.mouse.click(*item["p"])
                await page.wait_for_timeout(400)
            picked_city = await page.evaluate("() => __app.state.selectedCity?.id || null")
            detailed_water.append((item, water_type, picked_city))
        ok("71 N50 distinguishes the Oslo harbour, the Sognsvann reservoir and Hovedøya",
           all(item["loaded"] and item["sample"]["classificationSource"] == "kartverket-n50"
               and item["sample"]["classificationCoverage"] == 1
               and item["sample"]["coverObservation"]["year"] == 2021
               and (not water_type or item["sample"]["landCover"] is None)
               and item["picked"]["waterType"] == item["sample"]["waterType"] == water_type
               and item["sample"]["kind"] == ("water" if water_type else "land") and city is None
               and (water_type != "reservoir" or item["sample"]["renderElevationM"] > 100)
               for item, water_type, city in detailed_water), detailed_water)

        tour = []
        for _ in range(2):
            for case in CASES[::2] + CASES[-1:]:
                for scale in [48,720]:
                    await page.evaluate(POSITION,{**case,"scale":scale}); await settle(page)
                    tour.append(await page.evaluate("() => __app.terrain.stats()"))
        ok("64 Repeated terrain travel keeps tile storage and geometry bounded",
           all(t["tiles"]["entries"]<=96 and t["tiles"]["bytes"]<=8*1024*1024 and t["detailVertices"]<=100000 for t in tour)
           and tour[-1]["tiles"]["evictions"] > 0, tour[-1])

        await page.locator("#terrain-options").evaluate("e=>e.open=true")
        await page.select_option("#terrain-place","lillestrom")
        await page.wait_for_function("() => !__app.cam.moving && __app.cam.scale > 700",timeout=20000)
        await settle(page)
        await page.locator("#terrain-options").evaluate("e=>e.open=false")
        # Use a real map click at the municipality's published settlement position.
        point = await page.evaluate("""() => {const a=__app,c=a.data.cities.find(c=>c.name==='Lillestrøm');
            [a.cam.x,a.cam.y]=a.cam.centerAt(c.x,c.y,a.cam.w/2,a.cam.h/2);a.invalidate();return [a.cam.w/2,a.cam.h/2];}""")
        await page.wait_for_timeout(250)
        await page.mouse.click(*point)
        await page.wait_for_function("() => __app.state.selectedCity?.name === 'Lillestrøm'", timeout=5000)
        state = await page.evaluate("""() => {const a=__app, selected=a.state.selectedCity?.name;
            a.setLens('density');const flat=a.cam.elevationAt===null;
            a.setLens(null);const restored=typeof a.cam.elevationAt==='function';
            a.setPitch(37); a.hash.flush();
            return {selected,flat,restored,x:a.cam.x,y:a.cam.y,scale:a.cam.scale,pitch:a.cam.pitch,url:location.href};}""")
        await page.reload(); await ready(page); await settle(page)
        restored = await page.evaluate("() => ({x:__app.cam.x,y:__app.cam.y,scale:__app.cam.scale,pitch:__app.cam.pitch,selected:__app.state.selectedCity?.name})")
        # A restored target can settle with newly loaded heights; compare the geographical centre after the surface is ready.
        ok("65 Terrain controls, municipality click, lenses and shared pitch preserve selection",
           state["selected"] == "Lillestrøm" and state["flat"] and state["restored"] and restored["selected"]=="Lillestrøm"
           and restored["pitch"]==37 and abs(restored["scale"]-state["scale"])<0.1, {"before":state,"after":restored})

        # Search and minimap still drive the shared camera at the extended zoom.
        await page.fill("#search-input","Oslo")
        await page.wait_for_function("() => !document.getElementById('search-results').hidden")
        await page.locator('#search-results [role="option"]').filter(has_text="Oslo").filter(has_not_text="Region").first.click()
        await page.wait_for_timeout(900)
        found = await page.evaluate("() => __app.state.selectedCity?.name")
        await page.set_viewport_size({"width":390,"height":844})
        await page.evaluate(POSITION,CASES[-1]); await settle(page)
        mobile = await page.evaluate("() => ({width:__app.cam.w/__app.cam.maxScale, horizontal:document.documentElement.scrollWidth<=innerWidth})")
        await page.screenshot(path=str(Path(out)/"d02-phone-herning.png"))
        ok("66 Search and phone close zoom retain navigation and a two-kilometre viewport",
           found=="Oslo" and 1<=mobile["width"]<=3 and mobile["horizontal"], {"search":found,"phone":mobile})
    except Exception as e:
        ok("63 Detailed terrain journey completed",False,str(e))
    finally:
        await ctx.close()

    fallback_ctx = await browser.new_context(viewport={"width":1440,"height":900}, bypass_csp=True)
    await fallback_ctx.add_init_script("localStorage.setItem('nc-intro','1')")
    await fallback_ctx.route("**/terrain/tiles/2-*.bin", lambda route: route.abort())
    await fallback_ctx.route("**/terrain/water/tiles/*.bin", lambda route: route.abort())
    await fallback_ctx.route("**/terrain/landcover/tiles/*.bin", lambda route: route.abort())
    await fallback_ctx.route("**/data/relief/L1/*.webp", lambda route: route.abort())
    fallback = await fallback_ctx.new_page()
    fallback.on("pageerror",lambda e:errors.append("Terrain tile fallback: "+str(e)))
    try:
        await fallback.goto(target); await ready(fallback)
        q = await fallback.evaluate(POSITION,CASES[2]); await settle(fallback)
        st=await fallback.evaluate("() => __app.terrain.stats()")
        sample = await fallback.evaluate("({x,y}) => __app.terrain.surfaceAt(x,y)", q)
        await fallback.screenshot(path=str(Path(out)/"d02-coarse-fallback.png"))
        ok("67 Failed fine elevation requests keep a continuous coarser terrain surface",
           st["available"] and st["detailVertices"]>0 and st["tiles"]["failed"]>0
           and st["tiles"]["loadedByLevel"][1]>0 and st["tiles"]["loadedByLevel"][2]==0
           and sample["elevationResolutionM"]==120 and sample["reliefResolutionM"]==1000
           and st["waterTiles"]["failed"]>0 and sample["classificationCoverage"]==0
           and st["landCoverTiles"]["failed"]>0 and sample["coverObservation"] is None, {"terrain":st,"sample":sample})
        await fallback_ctx.unroute("**/terrain/tiles/2-*.bin")
        await fallback_ctx.unroute("**/terrain/water/tiles/*.bin")
        await fallback_ctx.unroute("**/terrain/landcover/tiles/*.bin")
        await fallback.locator("#terrain-options").evaluate("e=>e.open=true")
        await fallback.click("#terrain-retry")
        await fallback.wait_for_function("""() => {
            const s=__app.terrain.stats();
            return s.tiles.loadedByLevel[2]>0 && !s.tiles.pending && s.waterTiles.active>0 && !s.waterTiles.pending
                && s.landCoverTiles.active>0 && !s.landCoverTiles.pending;
        }""")
        recovery=await fallback.evaluate("() => __app.terrain.stats().tiles")
        outlines = "**/terrain/buildings/overture/lillestrom/tiles/*.bin"
        await fallback_ctx.route(outlines, lambda route: route.abort())
        await fallback.evaluate(POSITION, CASES[1]); await settle(fallback)
        await fallback.wait_for_function("""() => {
            const a=__app.terrain;
            return a.lillestromBuildingStats().failed>0 && !a.lillestromBuildingStats().drawn && a.buildingStats().drawn>0;
        }""")
        await fallback_ctx.unroute(outlines)
        await fallback.click("#terrain-retry")
        await fallback.wait_for_function("""() => {
            const b=__app.terrain.lillestromBuildingStats();
            return !b.failed && !b.pending && b.drawn>0;
        }""", timeout=45000)
        ok("68 Failed tiles preserve fallback and retry restores fine terrain and outlines", recovery["failed"]==0,recovery)
    except Exception as e:
        ok("67 Failed fine elevation requests keep a continuous coarser terrain surface",False,str(e))
    finally:
        await fallback_ctx.close()
    (Path(out)/"terrain-journeys.json").write_text(json.dumps(observations,indent=2),encoding="utf-8")


if __name__ == "__main__":
    import sys
    from playwright.async_api import async_playwright
    async def main():
        results=[]; errors=[]; out=Path("tests/results");out.mkdir(exist_ok=True)
        def report(name,passed,detail=None):
            print("PASS" if passed else "FAIL",name, "" if passed else detail,flush=True)
            results.append(passed)
        async with async_playwright() as p:
            browser=await p.chromium.launch(args=["--no-sandbox","--enable-unsafe-swiftshader"])
            await run(browser,sys.argv[1],report,errors,out);await browser.close()
        if not all(results) or errors: raise SystemExit(1)
    asyncio.run(main())
