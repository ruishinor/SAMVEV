from pathlib import Path
import json
from playwright.async_api import expect
async def run(browser,url,ok,errors,out):
    observations=[]
    costs=[]
    try:
        for mobile in (False,True):
            ctx=await browser.new_context(viewport={"width":390 if mobile else 1440,"height":844 if mobile else 900},is_mobile=mobile,has_touch=mobile)
            page=await ctx.new_page()
            requests=[]
            page.on("request",lambda r:requests.append(r.url) if "/data/territories/" in r.url else None)
            page.on("pageerror",lambda e:errors.append("Territory map: "+str(e)))
            try:
                await page.goto(url.split("?")[0].split("#")[0].rstrip("/")+"/territories/")
                await expect(page.locator("#name")).to_have_text("Svalbard")
                await expect(page.locator("#population")).to_contain_text("2,904")
                await expect(page.locator(".map-land")).to_have_count(1)
                await expect(page.locator("#fit")).to_be_enabled()
                await expect(page.locator("#place-search")).to_be_enabled()
                assert len(requests)==1 and requests[0].endswith("/NO-SV.json"),requests
                costs.append({"viewport":"phone" if mobile else "desktop","phase":"first-territory","navigationMs":await page.evaluate("()=>performance.now()"),"resources":await page.evaluate("""()=>performance.getEntriesByType(\'resource\').filter(e=>e.name.includes(\'/data/territories/\')||e.name.endsWith(\'/data/north-atlantic.json\')).map(e=>({name:e.name,decodedBodySize:e.decodedBodySize,encodedBodySize:e.encodedBodySize,transferSize:e.transferSize,durationMs:e.duration}))""")})
                initial=await page.locator("#territory-map").get_attribute("viewBox")
                await page.locator("#zoom-in").click()
                assert await page.locator("#territory-map").get_attribute("viewBox")!=initial
                await page.locator("#fit").click()
                await expect(page.locator("#territory-map")).to_have_attribute("viewBox",initial)
                start=await page.evaluate("()=>performance.now()")
                await page.select_option("#territory","territory:GL")
                await expect(page.locator("#population")).to_contain_text("56,740")
                await page.evaluate("()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve)))")
                elapsed=await page.evaluate("()=>performance.now()")-start
                await page.locator("#place-search").fill("Nuuk")
                await page.locator("#places").get_by_role("button",name="Nuuk",exact=True).click()
                await expect(page.locator("#place-detail")).to_contain_text("Nuuk")
                assert "place=" in page.url
                costs.append({"viewport":"phone" if mobile else "desktop","phase":"greenland-switch","selectionAndPaintMs":elapsed,"resources":await page.evaluate("""()=>performance.getEntriesByType('resource').filter(e=>e.name.includes('/data/territories/')||e.name.endsWith('/data/north-atlantic.json')).map(e=>({name:e.name,decodedBodySize:e.decodedBodySize,encodedBodySize:e.encodedBodySize,transferSize:e.transferSize,durationMs:e.duration}))""")})
                await page.reload()
                await expect(page.locator("#place-detail")).to_contain_text("Nuuk")
                await page.route("**/data/territories/NO-JM.json",lambda route:route.fulfill(status=503,body="unavailable"))
                await page.select_option("#territory","territory:NO-JM")
                await expect(page.locator("#retry")).to_be_visible()
                await expect(page.locator("#place-detail")).to_contain_text("Nuuk")
                await page.unroute("**/data/territories/NO-JM.json")
                await page.locator("#retry").click()
                await expect(page.locator("#population")).to_contain_text("No published population")
                await page.go_back()
                await expect(page.locator("#place-detail")).to_contain_text("Nuuk")
                await page.select_option("#territory","territory:FO")
                await expect(page.locator("#population")).to_contain_text("54,981")
                assert await page.evaluate("()=>document.documentElement.scrollWidth<=innerWidth")
                await expect(page.locator("#reporting-scope")).to_contain_text("Faroe Islands")
                costs.append({"viewport":"phone" if mobile else "desktop","phase":"navigation","requests":requests,"resources":await page.evaluate("""()=>performance.getEntriesByType('resource').filter(e=>e.name.includes('/data/territories/')||e.name.endsWith('/data/north-atlantic.json')).map(e=>({name:e.name,decodedBodySize:e.decodedBodySize,encodedBodySize:e.encodedBodySize,transferSize:e.transferSize,durationMs:e.duration}))""")})
                await page.screenshot(path=str(Path(out)/("territories-phone.png" if mobile else "territories-desktop.png")),full_page=True)
                # Primary-map acceptance: one camera, one unchanged mainland grid and source coordinates.
                root=url.split("#")[0]
                await page.goto(root+"#territory=territory%3AFO")
                await expect(page.locator("#city-panel .cp-name")).to_contain_text("Faroe Islands",timeout=30000)
                await page.wait_for_function("()=>window.__app?.territories?.loaded().includes('territory:FO') && !window.__app.cam.moving")
                await expect(page.locator("#city-panel")).to_contain_text("54,981")
                assert await page.evaluate("""()=>{const a=window.__app;return a.w.grid.size===173*236 && a.cam.bounds.x0<0 && a.cam.x<0 && a.staticLayers().some(l=>l.id==='north-atlantic-territories')}""")
                await page.wait_for_function("()=>location.hash.includes('at=')")
                await page.reload()
                await expect(page.locator("#city-panel .cp-name")).to_contain_text("Faroe Islands",timeout=30000)
                await page.goto(root+"#territory=territory%3AGL")
                await expect(page.locator("#city-panel .cp-name")).to_contain_text("Greenland",timeout=30000)
                await expect(page.locator("#city-panel")).to_contain_text("56,740")
                await page.goto(root+"#territory=territory%3ANO-JM")
                await expect(page.locator("#city-panel .cp-name")).to_have_text("Jan Mayen",timeout=30000)
                await expect(page.locator("#city-panel")).to_contain_text("No published population")
                await page.goto(root+"#territory=territory%3ANO-SV")
                await expect(page.locator("#city-panel .cp-name")).to_have_text("Svalbard",timeout=30000)
                await expect(page.locator("#city-panel")).to_contain_text("2,904")
                if not mobile:
                    await page.locator("#search-input").fill("Nuuk")
                    await page.locator("#search-results").get_by_role("option").filter(has_text="Nuuk").click()
                    await expect(page.locator("#city-panel .cp-name")).to_have_text("Nuuk")
                await page.wait_for_function("()=>!window.__app.cam.moving")
                await page.screenshot(path=str(Path(out)/("territories-main-phone.png" if mobile else "territories-main-desktop.png")))
                costs.append({"viewport":"phone" if mobile else "desktop","phase":"primary-map","resources":await page.evaluate("""()=>performance.getEntriesByType('resource').filter(e=>e.name.includes('/data/territories/')||e.name.endsWith('/data/north-atlantic.json')).map(e=>({name:e.name,decodedBodySize:e.decodedBodySize,encodedBodySize:e.encodedBodySize,transferSize:e.transferSize,durationMs:e.duration}))""")})
                # Detail packets are loaded only for visible close views.
                await page.wait_for_function("()=>window.__app?.territories?.detailStats().index")
                assert not await page.evaluate("()=>window.__app.territories.detailStats().packets.length"), "Hidden detail fetched"
                await page.evaluate("""async()=>{const a=window.__app;await a.territories.select('territory:GL');return a.territories.openDetail('nuuk')}""")
                await page.wait_for_function("""()=>{const a=window.__app;return !a.cam.moving && Math.abs(a.cam.w/a.cam.scale-2)<.02 && a.territories.detailStats().packets.includes('nuuk.json') && a.territories.detailStats().images.includes('nuuk-relief.png')}""",timeout=30000)
                await page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
                detail=await page.evaluate("""()=>{const a=window.__app;return {widthKm:a.cam.w/a.cam.scale,stats:a.territories.detailStats(),resources:performance.getEntriesByType('resource').filter(e=>e.name.includes('/data/territory-detail/')).map(e=>({name:e.name,decodedBodySize:e.decodedBodySize,encodedBodySize:e.encodedBodySize,transferSize:e.transferSize,durationMs:e.duration}))}}""")
                assert set(detail["stats"]["packets"])=={"nuuk.json"},detail
                assert not detail["stats"]["failed"],detail
                assert len([r for r in detail["resources"] if r["name"].endswith("/nuuk.json")])==1,detail
                costs.append({"viewport":"phone" if mobile else "desktop","phase":"nuuk-2km",**detail})
                await page.screenshot(path=str(Path(out)/("nuuk-detail-phone.png" if mobile else "nuuk-detail-desktop.png")))
                observations.append("phone" if mobile else "desktop")
            finally: await ctx.close()
        (Path(out)/"territorial-load-costs.json").write_text(json.dumps(costs,indent=2))
        ok("82 North Atlantic navigation, independent population domains and shareable location",len(observations)==2,observations)
    except Exception as e:
        ok("82 North Atlantic navigation, independent population domains and shareable location",False,{"completed":observations,"error":str(e)})
