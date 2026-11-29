"""Bounded landscape viewport measurements in the existing WebGL terrain journeys."""
import json
from pathlib import Path

async def run(browser,url,ok,errors,out):
    target=url.split("?")[0].rstrip("/")+"/?renderer=webgl&pitch=0"
    ctx=await browser.new_context(viewport={"width":1440,"height":900},bypass_csp=True)
    await ctx.add_init_script("localStorage.setItem('nc-intro','1')")
    page=await ctx.new_page()
    page.on("pageerror",lambda e: errors.append("Landscape: "+str(e)))
    rows=[]
    try:
        await page.goto(target)
        await page.wait_for_function("() => window.__app?.terrain?.stats()?.available && !!window.__app.terrain.landscapeStats && !document.getElementById('opening')",timeout=30000)
        idx=await page.evaluate("() => fetch('terrain/landscape/index.json').then(r=>r.json())")
        for pilot in ("oslo-lillestrom","aurland","herning"):
            tile=max((t for t in idx["tiles"] if t["pilot"]==pilot),key=lambda t:t["features"])
            for width in ((2.5,) if pilot=="herning" else (8.5,2.5)):
                for pitch in (0,45):
                    await page.evaluate("""({tile,width,pitch})=>{
                      const a=__app,c=a.cam;a.setLens(null);a.setPitch(pitch);c.stop();
                      c.scale=c.clampScale(c.w/width);
                      [c.x,c.y]=c.centerAt((tile.x+.5)*3.84,(tile.y+.5)*3.84,c.w/2,c.h/2);a.invalidate();
                    }""",{"tile":tile,"width":width,"pitch":pitch})
                    await page.wait_for_function("""({pilot,width})=>{
                      const a=__app,s=a.terrain.landscapeStats(),t=a.terrain.stats();
                      return s.active>0&&s.drawn>0&&s.pilots.includes(pilot)&&!s.pending&&
                        Math.abs(s.widthKm-width)<.1&&!t.tiles.pending&&!t.waterTiles?.pending&&!t.landCoverTiles?.pending;
                    }""",arg={"pilot":pilot,"width":width},timeout=30000)
                    samples=[]
                    for _ in range(3):
                        await page.evaluate("""()=>new Promise(resolve=>{__app.invalidate();
                          requestAnimationFrame(()=>requestAnimationFrame(resolve));})""")
                        samples.append(await page.evaluate("()=>__app.terrain.landscapeStats()"))
                    row={"pilot":pilot,"widthKm":width,"pitch":pitch,"samples":samples,"perf":await page.evaluate("()=>__perf()")}
                    rows.append(row)
                    await page.screenshot(path=str(Path(out)/f"w06-{pilot}-{width}-{pitch}.png"))
        ok("78 Landscape source tiles render at bounded scale, with no draw-budget truncation",
           all(s["drawn"]>0 and not s["truncated"] and s["bytes"]<=48*1024*1024 and s["failed"]==0
               and s["payloadBytes"]<=16*2*1024*1024
               for row in rows for s in row["samples"]),rows)
        await page.evaluate("()=>{__app.setLens('density');__app.invalidate()}")
        await page.wait_for_function("()=>{const s=__app.terrain.landscapeStats();return !s.active&&!s.drawn&&!s.entries}",timeout=15000)
        await page.evaluate("()=>{const a=__app;a.setLens(null);a.cam.stop();a.cam.scale=a.cam.clampScale(a.cam.w/20);a.invalidate()}")
        await page.wait_for_function("()=>{const s=__app.terrain.landscapeStats();return !s.active&&!s.drawn&&!s.entries}",timeout=15000)
        ok("79 Landscape layer does not draw on statistical lenses or above 10 km",True)
    except Exception as e:
        ok("78 Landscape viewport and scale transitions",False,str(e))
    finally:
        Path(out).mkdir(parents=True,exist_ok=True)
        (Path(out)/"w06-landscape.json").write_text(json.dumps(rows,indent=2),encoding="utf-8")
        await ctx.close()

if __name__=="__main__":
    import asyncio,sys
    from playwright.async_api import async_playwright
    async def main():
        results=[];errors=[]
        def report(name,passed,detail=None):
            print("PASS" if passed else "FAIL",name,"" if passed else detail,flush=True)
            results.append(passed)
        async with async_playwright() as p:
            browser=await p.chromium.launch(args=["--no-sandbox","--enable-unsafe-swiftshader"])
            await run(browser,sys.argv[1],report,errors,Path("tests/results"))
            await browser.close()
        if not all(results) or errors: raise SystemExit(1)
    asyncio.run(main())
