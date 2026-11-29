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
        ok("73 D08 source positions and terrain-projected hits for representative resources, airports and landmarks",
           len(observations)==len(cases), observations)
    except Exception as exc:
        ok("73 D08 source positions and terrain-projected hits for representative resources, airports and landmarks",
           False, {"completed": observations, "error": str(exc)})
    finally:
        await ctx.close()
