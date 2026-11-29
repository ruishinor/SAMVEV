from pathlib import Path
from journeys_detailed_terrain import POSITION,ready,settle
async def run(browser,url,ok,errors,out):
    ctx=await browser.new_context(viewport={"width":1440,"height":900},bypass_csp=True)
    await ctx.add_init_script("localStorage.setItem('nc-intro','1')")
    page=await ctx.new_page()
    page.on("pageerror",lambda e:errors.append("D06 Overture: "+str(e)))
    obs={}
    try:
        await page.goto(url.split("?")[0].rstrip("/")+"/?renderer=webgl&pitch=30")
        await ready(page)
        await page.evaluate(POSITION,{"lon":7.236,"lat":60.909,"scale":720})
        await settle(page)
        await page.wait_for_function("()=>{const s=__app.terrain.overtureBuildingStats();return s.aurland.drawn>0&&!s.aurland.pending&&s.oslo.active===0&&!document.getElementById('terrain-overture-attribution').hidden}",timeout=30000)
        obs["aurland"]=await page.evaluate("()=>({stats:__app.terrain.overtureBuildingStats(),perf:__perf()})")
        await page.screenshot(path=str(Path(out)/"d06-overture-aurland.png"))
        await page.evaluate(POSITION,{"lon":10.7522,"lat":59.9139,"scale":720})
        await settle(page)
        await page.wait_for_function("()=>__app.terrain.buildingStats().drawn>0&&!__app.terrain.buildingStats().pending")
        assert await page.evaluate("()=>__app.terrain.overtureBuildingStats().oslo.active===0")
        await page.locator("#terrain-options").evaluate("e=>e.open=true")
        await page.check("#terrain-overture-oslo")
        await page.locator("#terrain-options").evaluate("e=>e.open=false")
        await page.wait_for_function("()=>{const s=__app.terrain.overtureBuildingStats().oslo;return s.drawn>0&&!s.pending&&!document.getElementById('terrain-overture-attribution').hidden}",timeout=30000)
        obs["oslo"]=await page.evaluate("()=>({stats:__app.terrain.overtureBuildingStats(),perf:__perf()})")
        await page.screenshot(path=str(Path(out)/"d06-overture-oslo.png"))
        await page.locator("#terrain-options").evaluate("e=>e.open=true")
        await page.uncheck("#terrain-overture-oslo")
        await page.locator("#terrain-options").evaluate("e=>e.open=false")
        await page.wait_for_function("()=>__app.terrain.overtureBuildingStats().oslo.active===0&&__app.terrain.buildingStats().drawn>0",timeout=30000)
        ok("77 D06 Overture actual footprints, source option, bounded storage and N50 fallback",all(v["stats"][k]["entries"]<=4 and v["stats"][k]["bytes"]<=64*1024*1024 for k,v in obs.items()),obs)
    except Exception as e:
        ok("77 D06 Overture actual footprints, source option, bounded storage and N50 fallback",False,{"observations":obs,"error":str(e)})
    finally:
        await ctx.close()
