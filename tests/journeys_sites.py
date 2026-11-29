"""Fixed-camera checks for the geographic resource and landmark symbols."""
from pathlib import Path


async def run(browser, url, ok, errors, out):
    ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, bypass_csp=True)
    await ctx.add_init_script("localStorage.setItem('nc-intro','1')")
    page = await ctx.new_page()
    page.on("pageerror", lambda e: errors.append("D08 sites: " + str(e)))
    observations = []
    cases = [
        ("resource", "Kvilldal", "hydro"),
        ("resource", "Kirunavaara", "metal_mine"),
        ("resource", "Troll", "oil_gas"),
        ("airport", "ENGM", "hubs"),
        ("wonder", "whs-55", "wonders"),
        ("wonder", "np-1", "wonders"),
    ]
    try:
        await page.goto(url.split("?")[0].rstrip("/") + "/?renderer=webgl&pitch=30")
        await page.wait_for_function("() => window.__app?.terrain.stats()?.available && __app.mapArt?.model?.wonders.length && __app.mapArt.model.airports.length", timeout=30000)
        for kind, name, group in cases:
            await page.evaluate("""({kind,name,group}) => {
                const a=__app,m=a.mapArt.model,c=a.cam;
                const row=kind==='resource' ? a.data.resources.items.find(x=>x.name===name && x.type===group)
                    : (kind==='airport'?m.airports:m.wonders).find(x=>x.data.id===name).data;
                a.clearSelection(); a.setLens(null);
                a.setShowResources(kind==='resource');
                a.setResourceFilter(kind==='resource'?{types:new Set([group])}:null);
                a.ui.setMapToggle('hubs',kind==='airport');
                a.ui.setMapToggle('wonders',kind==='wonder');
                c.stop(); c.scale=c.clampScale(48);
                [c.x,c.y]=c.centerAt(row.x,row.y,c.w/2,c.h/2);
                a.invalidate();
            }""", {"kind": kind, "name": name, "group": group})
            await page.wait_for_function("""({kind,name,group}) => {
                const a=__app,m=a.mapArt.model,c=a.cam;
                const row=kind==='resource' ? a.data.resources.items.find(x=>x.name===name && x.type===group)
                    : (kind==='airport'?m.airports:m.wonders).find(x=>x.data.id===name).data;
                const p=c.toScreenSurface(row.x,row.y);
                if(kind==='resource') return a.hitResource(...p)===row;
                const hit=a.hitLayer(...p);
                return hit?.layer===group && hit.item.data===row && hit.item.geographicAnchor &&
                    hit.item.x===row.x && hit.item.y===row.y;
            }""", arg={"kind": kind, "name": name, "group": group}, timeout=15000)
            await page.wait_for_timeout(250)
            observations.append({"site": name, "perf": await page.evaluate("window.__perf()")})
            await page.screenshot(path=str(Path(out) / f"d08-{kind}-{name}.png"))
        details = await run_details(browser, url, errors, out)
        ok("75 D08 source positions, site search and terrain-projected selection",
           len(observations) == len(cases) and details["passed"], {"anchors": observations, "details": details})
    except Exception as exc:
        ok("75 D08 source positions, site search and terrain-projected selection",
           False, {"completed": observations, "error": str(exc)})
    finally:
        await ctx.close()


async def run_details(browser, url, errors, out):
    ctx = await browser.new_context(viewport={"width": 1440, "height": 900}, bypass_csp=True)
    await ctx.add_init_script("localStorage.setItem('nc-intro','1')")
    page = await ctx.new_page()
    page.on("pageerror", lambda e: errors.append("D08 details: " + str(e)))
    base = url.split("?")[0].rstrip("/") + "/"
    try:
        await page.goto(base + "?renderer=webgl&pitch=30")
        await page.wait_for_function("() => window.__app?.mapArt?.siteDetails.sites().length === 12")
        await page.fill("#search-input", "CPH")
        await page.keyboard.press("Enter")
        card = page.locator("#site-details-card")
        await card.wait_for(state="visible")
        airport = await card.inner_text()
        await page.keyboard.press("Escape")
        await card.wait_for(state="hidden")
        search_focus = await page.locator("#search-input").evaluate("input => document.activeElement === input")
        await page.locator("#search-input").blur()

        hit = await page.evaluate("""() => {
            const a = __app, c = a.cam, site = a.mapArt.siteDetails.sites().find(s => s.key === 'kastrup');
            const layer = a.staticLayers().find(l => l.id === 'site-details');
            const [start, end] = site.shape.paths[0];
            const x = start[0]*0.8 + end[0]*0.2, y = start[1]*0.8 + end[1]*0.2;
            const set = scale => {
                c.stop(); c.scale = scale;
                [c.x, c.y] = c.centerAt(x, y, c.w/2, c.h/2);
                a.invalidate();
                const [mx, my] = c.toScreenSurface(x, y);
                return layer.hit(...c.toWorld(mx, my), c.scale*a.w.grid.R, mx, my)?.key || null;
            };
            const before = set(site.map.minScale - 1);
            const after = set(32);
            a.ui.setMapToggle('hubs', false);
            const hidden = set(c.scale);
            a.ui.setMapToggle('hubs', true);
            a.setLens(a.lensById.keys().next().value);
            const lens = set(c.scale);
            a.setLens(null);
            set(32);
            return { before, after, hidden, lens, point: c.toScreenSurface(x, y) };
        }""")
        await page.wait_for_function("p => __app.hitLayer(...p)?.item?.key === 'kastrup'", arg=hit["point"])
        await page.mouse.click(*hit["point"])
        await card.wait_for(state="visible")
        clicked = await card.locator("h3").inner_text()
        await page.screenshot(path=str(Path(out) / "d08-site-details-kastrup.png"))

        await page.goto(base)
        await page.wait_for_function("() => window.__app?.mapArt?.siteDetails.sites().length === 12")
        await page.fill("#search-input", "Kronborg")
        await page.keyboard.press("Enter")
        switch = card.get_by_role("link", name="Open close terrain view")
        await switch.wait_for(state="visible")
        await switch.click()
        await page.wait_for_function("() => window.__app?.terrain.stats()?.available && __app.cam.scale >= 42")
        castle = await card.inner_text()
        passed = (search_focus and "29,833,794 arrivals and departures" in airport and "Passengers (2024)" in airport
                  and hit["before"] is None and hit["after"] == "kastrup" and hit["hidden"] is None and hit["lens"] is None
                  and "Kastrup" in clicked and "Main castle outline and courtyard" in castle)
        return {"passed": passed, "airport": airport, "hit": hit, "castle": castle, "search_focus": search_focus}
    finally:
        await ctx.close()
