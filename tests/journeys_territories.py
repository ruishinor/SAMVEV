from pathlib import Path
import json
import os
from playwright.async_api import expect

async def run(browser,url,ok,errors,out):
    observations=[]
    costs=[]
    try:
        root=url.split("?")[0].split("#")[0].rstrip("/")+"/"
        for mobile in (False,True):
            ctx=await browser.new_context(viewport={"width":390 if mobile else 1440,"height":844 if mobile else 900},
                                          device_scale_factor=3 if mobile else 1,is_mobile=mobile,has_touch=mobile)
            page=await ctx.new_page()
            requests=[]
            page.on("request",lambda r:requests.append(r.url) if "/data/territories/" in r.url else None)
            page.on("pageerror",lambda e:errors.append("Territory map: "+str(e)))
            panel=page.locator("#city-panel")
            title=panel.locator(".cp-name")
            async def settle():
                await page.wait_for_function("()=>window.__app?.territories && !window.__app.cam.moving")
            async def activate(button):
                if mobile:
                    await button.tap()
                else:
                    await button.click()
            async def select(id,expected,place=None):
                assert await page.evaluate("([id,place])=>window.__app.territories.select(id,place)",[id,place])
                await expect(title).to_contain_text(expected)
                await settle()
            try:
                # Historical links now resolve to the same app; preserve entity and place identity.
                await page.goto(root+"territories/?entity=territory%3AFO&place=ne-place%3A1159146943")
                await expect(title).to_have_text("Tórshavn",timeout=30000)
                await settle()
                await page.wait_for_function("()=>__app.extendedGeography?.waterShape?.[0]>0",timeout=30000)
                assert await page.evaluate("()=>__app.staticLayers().some(l=>l.id==='north-atlantic-water') && __app.staticLayers().some(l=>l.id==='world-context')")
                assert await page.locator(".brand-emblem").evaluate("el=>el.tagName.toLowerCase()==='img' && el.complete && el.naturalWidth>0 && el.getBoundingClientRect().width>0")
                if not mobile:
                    assert await page.locator(".tb-buttons").evaluate("el=>el.getBoundingClientRect().right<=innerWidth"), "Desktop action buttons clipped"
                assert await page.evaluate("""async()=>{const {legacySeaOpacity}=await import('./js/app/extended-geography.js');const b=[0,0,1800,2100];return legacySeaOpacity({x0:-100,y0:0,x1:1800,y1:2100},b)===0&&legacySeaOpacity({x0:0,y0:300,x1:100,y1:400},b)===0&&legacySeaOpacity({x0:300,y0:300,x1:400,y1:400},b)===1}""")
                assert "/territories/" not in page.url
                assert await page.evaluate("""()=>{const a=window.__app;return a.w.grid.size===173*236 && a.cam.bounds.x0<0 && a.staticLayers().some(l=>l.id==='north-atlantic-territories')}""")
                await expect(panel).to_contain_text("54,981")
                await page.wait_for_function("()=>location.hash.includes('at=')")
                await page.reload()
                await expect(title).to_have_text("Tórshavn",timeout=30000)
                await settle()
                await select("territory:FO","Faroe Islands")
                await expect(panel).to_contain_text("54,981")
                # Block a previously unloaded packet; retry must not erase the old successful profile.
                await page.route("**/data/territories/NO-JM.json",lambda route:route.fulfill(status=503,body="unavailable"))
                if not await page.evaluate("()=>window.__app.territories.loaded().includes('territory:NO-JM')"):
                    assert not await page.evaluate("()=>window.__app.territories.select('territory:NO-JM')")
                    await expect(title).to_contain_text("Faroe Islands")
                await page.unroute("**/data/territories/NO-JM.json")
                await select("territory:NO-JM","Jan Mayen")
                await expect(panel).to_contain_text("No published population")
                await expect(panel).to_contain_text("J50 map data")
                await select("territory:NO-SV","Svalbard")
                await expect(panel).to_contain_text("2,904")
                await select("territory:GL","Greenland")
                await expect(panel).to_contain_text("56,740")
                await select("territory:GL","Nuuk","ne-place:1159150939")
                await page.wait_for_function("()=>new URLSearchParams(location.hash.slice(1)).get('territory')?.includes('1159150939')")
                await expect(panel).to_contain_text("Greenland")
                await expect(panel).to_contain_text("Not included in mainland totals")
                if not mobile:
                    await page.locator("#search-input").fill("Tórshavn")
                    await page.locator("#search-results").get_by_role("option").filter(has_text="Tórshavn").click()
                    await expect(title).to_have_text("Tórshavn")
                    await settle()
                await page.screenshot(path=str(Path(out)/("territories-main-phone.png" if mobile else "territories-main-desktop.png")))
                # Collapse details without clearing the selected territory; use real pointer activation.
                selected_title=(await title.text_content()).strip()  # DOM text, not CSS-transformed uppercase
                await activate(panel.locator(".cp-collapse"))
                assert await page.evaluate("""()=>{const a=document.getElementById('btn-inspector').getBoundingClientRect(),
                  t=document.getElementById('terrain-status').getBoundingClientRect();
                  return !t.width||a.bottom<=t.top}"""), "Inspector restore overlaps terrain controls"
                toggle=page.locator("#btn-minimap")
                if await toggle.get_attribute("aria-expanded")=="false":
                    await activate(toggle)
                await page.evaluate("()=>{const a=__app,b=a.cam.bounds;a.fitBounds(b.x0,b.y0,b.x1,b.y1)}")
                await settle()
                # The viewport cue is absent at coverage-wide zoom, and present only
                # when both linear extents have shrunk by at least 25%.
                assert await page.evaluate("""async()=>{const {viewportMarker}=await import('./js/ui/minimap.js');const b={x0:0,y0:0,x1:100,y1:100};const v=(w,h)=>({x0:0,y0:0,x1:w,y1:h});return viewportMarker(v(100,100),b,230,230)===null&&viewportMarker(v(76,50),b,230,230)===null&&viewportMarker(v(50,76),b,230,230)===null&&viewportMarker(v(75,75),b,230,230)!==null&&viewportMarker(v(1,1),b,230,230)!==null}""")
                assert await page.evaluate("""()=>{const m=__app.minimap; m.draw();return m.canvas.toDataURL()===m.base.toDataURL()}"""), "Viewport marker visible at full coverage"
                assert await page.evaluate("""()=>{const m=__app.minimap;
                  return m.canvas.width===Math.round(m.cssW*devicePixelRatio)}"""), "Incorrect minimap backing size"
                await page.screenshot(path=str(Path(out)/("territories-full-phone.png" if mobile else "territories-full-desktop.png")))
                await page.evaluate("()=>__app.fitBounds(-1600,-750,-400,-50)")
                await settle()
                assert await page.evaluate("""()=>{const m=__app.minimap; m.draw();return m.canvas.toDataURL()!==m.base.toDataURL()}"""), "Viewport marker missing at regional zoom"
                await page.screenshot(path=str(Path(out)/("territories-marker-phone.png" if mobile else "territories-marker-desktop.png")))
                thumbnail=page.locator("#minimap")
                before_jump=await page.evaluate("()=>[__app.cam.x,__app.cam.y]")
                if mobile:
                    await thumbnail.tap(position={"x":65,"y":70})
                    layers=page.get_by_role("button",name="Map layers",exact=True)
                    await activate(layers)
                    await expect(layers).to_have_attribute("aria-expanded","true")
                    await activate(layers)
                else:
                    rect=await thumbnail.bounding_box()
                    await page.mouse.move(rect["x"]+75,rect["y"]+80)
                    await page.mouse.down()
                    await page.mouse.move(rect["x"]+110,rect["y"]+100,steps=4)
                    await page.mouse.up()
                await settle()
                assert await page.evaluate("([x,y])=>Math.hypot(__app.cam.x-x,__app.cam.y-y)>80",before_jump), "Minimap did not move the camera"
                await activate(toggle)
                await expect(toggle).to_have_attribute("aria-expanded","false")
                reset=page.locator("#btn-reset-view")
                await expect(reset).to_be_visible()
                if not mobile:
                    assert await reset.evaluate("""el=>{const a=el.getBoundingClientRect(),b=document.getElementById('lens-area').getBoundingClientRect();return a.right<=b.left}""")
                else:
                    assert await reset.evaluate("""el=>{const a=el.getBoundingClientRect(),n=document.getElementById('mobile-nav').getBoundingClientRect(),l=document.getElementById('btn-maplayers-mobile'),t=document.getElementById('btn-minimap').getBoundingClientRect();return a.bottom<=n.top&&t.right<=a.left&&(!l.getClientRects().length||a.right<=l.getBoundingClientRect().left)}"""), "Mobile map controls overlap navigation or each other"
                if mobile:
                    await activate(reset)
                else:
                    await toggle.focus()
                    await page.keyboard.press("Tab")
                    await expect(reset).to_be_focused()
                    assert await reset.evaluate("el=>el.matches(':focus-visible')")
                    await page.keyboard.press("Enter")
                await settle()
                assert await page.evaluate("()=>__app.cam.x>=0 && __app.cam.y>=0 && __app.cam.pitch===0")
                await activate(page.locator("#btn-inspector"))
                await expect(title).to_have_text(selected_title)
                assert await page.evaluate("()=>document.documentElement.scrollWidth<=innerWidth")
                costs.append({"viewport":"phone" if mobile else "desktop","requests":requests,"resources":await page.evaluate("""()=>performance.getEntriesByType('resource').filter(e=>e.name.includes('/data/territories/')||e.name.endsWith('/data/north-atlantic.json')).map(e=>({name:e.name,decodedBodySize:e.decodedBodySize,encodedBodySize:e.encodedBodySize,transferSize:e.transferSize,durationMs:e.duration}))""")})
                # Detail packets are loaded only for visible close views.
                await page.wait_for_function("()=>window.__app?.territories?.detailStats().index")
                assert not await page.evaluate("()=>window.__app.territories.detailStats().packets.length"), "Hidden detail fetched"
                await select("territory:GL","Nuuk","ne-place:1159150939")
                await activate(panel.get_by_role("button",name="Explore detailed 2 km view"))
                await page.wait_for_function("""()=>{const a=window.__app;return !a.cam.moving && Math.abs(a.cam.w/a.cam.scale-2)<.02 && a.territories.detailStats().packets.includes('nuuk.json') && a.territories.detailStats().images.includes('nuuk-relief.png')}""",timeout=30000)
                await page.evaluate("()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r)))")
                detail=await page.evaluate("""()=>{const a=window.__app;return {widthKm:a.cam.w/a.cam.scale,stats:a.territories.detailStats(),resources:performance.getEntriesByType('resource').filter(e=>e.name.includes('/data/territory-detail/')).map(e=>({name:e.name,decodedBodySize:e.decodedBodySize,encodedBodySize:e.encodedBodySize,transferSize:e.transferSize,durationMs:e.duration}))}}""")
                assert set(detail["stats"]["packets"])=={"nuuk.json"},detail
                assert not detail["stats"]["failed"],detail
                assert len([r for r in detail["resources"] if r["name"].endswith("/nuuk.json")])==1,detail
                costs.append({"viewport":"phone" if mobile else "desktop","phase":"nuuk-2km",**detail})
                await page.screenshot(path=str(Path(out)/("nuuk-detail-phone.png" if mobile else "nuuk-detail-desktop.png")))
                if not mobile:
                    selection=await page.evaluate("()=>__app.shareInfo().selection")
                    assert selection["kind"]=="place" and selection["name"]=="Nuuk" and "Greenland" in selection["sub"],selection
                    share=page.get_by_role("button",name="Share this view",exact=True)
                    await share.click()
                    async with page.expect_download() as pending_download:
                        await page.get_by_role("button",name="Download image",exact=False).click()
                    download=await pending_download.value
                    assert download.suggested_filename=="samvev-terrain-nuuk.png"
                    await download.save_as(Path(out)/"nuuk-export.png")
                    await share.click()
                await select("territory:FO","Tórshavn","ne-place:1159146943")
                await expect(panel).to_contain_text("selected ponds and streams")
                faroe_preview = os.environ.get("SAMVEV_FAROE_RUNTIME_PREVIEW") == "1"
                if faroe_preview:
                    await expect(panel).to_contain_text("Faroese Environment Agency")
                    await expect(panel.get_by_role("link",name="Detail sources and reuse")).to_have_attribute("href","data/territory-detail/sources.html")
                await activate(panel.get_by_role("button",name="Explore detailed 2 km view"))
                await page.wait_for_function("""()=>{const a=__app;return !a.cam.moving &&
                  Math.abs(a.cam.w/a.cam.scale-2)<.02 && a.territories.detailStats().packets.includes('torshavn.json')}""")
                if faroe_preview:
                    await page.wait_for_function("""()=>{const s=__app.territories.detailStats(),d=s.drawn['torshavn-official-candidate.json'];return d?.['building-area']>0&&d?.['road-or-path']>0&&s.packets.includes('torshavn.json')&&s.packets.includes('torshavn-official-candidate.json')}""",timeout=30000)
                    faroe=await page.evaluate("""()=>({stats:__app.territories.detailStats(),resources:performance.getEntriesByType('resource').filter(e=>e.name.endsWith('/torshavn-official-candidate.json')).map(e=>({decodedBodySize:e.decodedBodySize,transferSize:e.transferSize}))})""")
                    assert len(faroe["resources"])==1 and 0<faroe["resources"][0]["decodedBodySize"]<=2*1024*1024,faroe
                    assert not faroe["stats"]["failed"],faroe
                    costs.append({"viewport":"phone" if mobile else "desktop","phase":"faroe-official-2km",**faroe})
                await page.screenshot(path=str(Path(out)/("torshavn-detail-phone.png" if mobile else "torshavn-detail-desktop.png")))
                await select("territory:NO-SV","Longyearbyen","ne-place:1159146433")
                await expect(panel).to_contain_text("selected buildings and roads")
                await activate(panel.get_by_role("button",name="Explore detailed 2 km view"))
                await page.wait_for_function("""()=>{const a=__app;return !a.cam.moving &&
                  Math.abs(a.cam.w/a.cam.scale-2)<.02 && a.territories.detailStats().packets.includes('longyearbyen.json')}""")
                assert not await page.evaluate("()=>__app.territories.detailStats().failed.length")
                await page.screenshot(path=str(Path(out)/("longyearbyen-detail-phone.png" if mobile else "longyearbyen-detail-desktop.png")))
                if not mobile:
                    await select("territory:NO-JM","Jan Mayen")
                    await activate(panel.get_by_role("button",name="Explore detailed 2 km view"))
                    await page.wait_for_function("""()=>{const a=__app;return !a.cam.moving &&
                      Math.abs(a.cam.w/a.cam.scale-2)<.02 && a.territories.detailStats().packets.includes('jan-mayen.json')}""")
                    assert await page.evaluate("()=>Math.hypot(__app.cam.x+10.074,__app.cam.y-56.600)<1"), "Jan Mayen detail is not framed near Olonkinbyen"
                    await page.screenshot(path=str(Path(out)/"jan-mayen-detail-desktop.png"))
                observations.append("phone" if mobile else "desktop")
            finally:
                await ctx.close()
        (Path(out)/"territorial-load-costs.json").write_text(json.dumps(costs,indent=2))
        ok("86 North Atlantic navigation, independent population domains and shareable location",len(observations)==2,observations)
    except Exception as e:
        ok("86 North Atlantic navigation, independent population domains and shareable location",False,{"completed":observations,"error":repr(e)})
