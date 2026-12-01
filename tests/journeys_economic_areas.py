from pathlib import Path
from journeys_detailed_terrain import ready,settle
async def run(browser,url,ok,errors,out):
    ctx=await browser.new_context(viewport={"width":1440,"height":900},bypass_csp=True)
    await ctx.add_init_script("localStorage.setItem('nc-intro','1')")
    p=await ctx.new_page()
    p.on("pageerror",lambda e:errors.append("D08 economic areas: "+str(e)))
    rows=[]
    try:
        await p.goto(url.split("?")[0].rstrip("/")+"/?renderer=webgl&pitch=0")
        await ready(p)
        await p.wait_for_function("()=>!!window.__app?.terrain.economicAreaStats")
        idx=await p.evaluate("()=>fetch('terrain/economic-areas/index.json').then(r=>r.json())")
        for pilot in ("oslo-lillestrom","aurland","herning","bergen","eidfjord","alesund"):
            t=max((t for t in idx["tiles"] if t["pilot"]==pilot),key=lambda x:x["vertices"])
            await p.evaluate("""t=>{const a=__app,c=a.cam;a.setLens(null);c.stop();c.scale=c.clampScale(c.w/3);
                [c.x,c.y]=c.centerAt((t.x+.5)*3.84,(t.y+.5)*3.84,c.w/2,c.h/2);a.invalidate()}""",t)
            await settle(p)
            await p.wait_for_function("""p=>{const s=__app.terrain.economicAreaStats();return s.active>0&&s.drawn>0&&!s.pending&&s.pilots.includes(p)}""",arg=pilot,timeout=30000)
            s=await p.evaluate("()=>__app.terrain.economicAreaStats()")
            assert s["entries"]<=16 and s["bytes"]<=8*1024*1024 and not s["truncated"] and s["failed"]==0
            if pilot=="herning": assert not await p.locator("#terrain-economic-osm-attribution").evaluate("e=>e.hidden")
            rows.append({"pilot":pilot,**s})
            await p.screenshot(path=str(Path(out)/f"d08-economic-{pilot}.png"))
        await p.evaluate("()=>__app.setLens('density')")
        await p.wait_for_function("()=>{const s=__app.terrain.economicAreaStats();return !s.active&&!s.drawn}")
        ok("81 D08 mapped economic-area boundaries, source separation and lens fallback",len(rows)==6,rows)
    except Exception as e:
        ok("81 D08 mapped economic-area boundaries, source separation and lens fallback",False,{"rows":rows,"error":str(e)})
    finally:
        await ctx.close()
