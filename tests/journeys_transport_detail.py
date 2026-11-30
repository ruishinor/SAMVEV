"""D07 actual transport geometry, separate providers and lens fallback."""
from pathlib import Path
from journeys_detailed_terrain import POSITION, ready, settle

async def run(browser,url,ok,errors,out):
    ctx=await browser.new_context(viewport={"width":1440,"height":900},bypass_csp=True)
    await ctx.add_init_script("localStorage.setItem('nc-intro','1')")
    page=await ctx.new_page()
    page.on("pageerror",lambda e:errors.append("D07: "+str(e)))
    observations=[]
    try:
        await page.goto(url.split("?")[0].rstrip("/")+"/?renderer=webgl&pitch=30")
        await ready(page)
        providers = [("n50", 10.7522, 59.9139, None), ("osm", 8.973, 56.139, None),
                     ("n50Bergen", 5.3221, 60.393, "bergen"), ("n50Eidfjord", 7.074, 60.467, "eidfjord"),
                     ("n50Alesund", 6.159, 62.474, "alesund")]
        for provider,lon,lat,pilot in providers:
            for width in (10,2):
                await page.evaluate(POSITION,{"lon":lon,"lat":lat,"scale":1440/width})
                await settle(page)
                await page.wait_for_function("""p=>{const s=__app.terrain.transportStats()[p];return s.active>0&&!s.pending&&s.drawn>0;}""",arg=provider,timeout=30000)
                s=await page.evaluate("()=>({transport:__app.terrain.transportStats(),perf:__perf()})")
                item=s["transport"][provider]
                assert item["entries"]<=16 and item["bytes"]<=32*1024*1024 and item["requests"]<=2
                assert all(s["transport"][other]["active"]==0 for other, *_ in providers if other != provider)
                if provider=="n50":
                    await page.wait_for_function("()=>__app.terrain.transportStats().nvdbOslo.active>0&&!__app.terrain.transportStats().nvdbOslo.pending&&!document.getElementById(\"terrain-nvdb-attribution\").hidden",timeout=30000)
                if pilot:
                    await page.wait_for_function("p => {const b=__app.terrain.localBuildingStats(p);return b.active>0&&b.drawn>0&&!b.pending;}",arg=pilot)
                    b = await page.evaluate("p => __app.terrain.localBuildingStats(p)",pilot)
                    assert b["entries"] <= 16 and b["bytes"] <= 32*1024*1024 and b["requests"] <= 2
                    assert "road" in item["kinds"], item
                    if pilot in ("eidfjord", "alesund"):
                        assert "rail" not in item["kinds"], item
                        if width==2:
                            point = {"eidfjord": [400.84164545,1355.84359457],
                                     "alesund": [381.17166682,1127.47955301]}[pilot]
                            picked = await page.evaluate("""point => {
                                const a=__app, screen=a.cam.toScreenSurface(...point);
                                const hit=a.terrain.transportHit(...screen);
                                return hit && {kind:hit.kind,provider:hit.provider};
                            }""", point)
                            assert picked == {"kind":"road","provider":"n50-"+pilot}, picked
                observations.append({"provider":provider,"width":width,**s})
                await page.screenshot(path=str(Path(out)/f"d07-{provider}-{width}.png"))
        await page.evaluate("()=>__app.setLens('density')")
        await page.wait_for_function("()=>Object.values(__app.terrain.transportStats()).every(s=>!s.active&&!s.drawn)")
        ok("76 D07 bounded actual transport layers and lens fallback",len(observations)==2*len(providers),observations)
    except Exception as e:
        ok("76 D07 bounded actual transport layers and lens fallback",False,{"observations":observations,"error":str(e)})
    finally:
        await ctx.close()
