"""Transport observations and filters in desktop and phone municipality panels."""
from playwright.async_api import expect


async def run(browser, url, ok, errors):
    for mobile in (False, True):
        ctx = await browser.new_context(viewport={"width": 390 if mobile else 1440, "height": 900},
                                        is_mobile=mobile, has_touch=mobile, reduced_motion="reduce")
        await ctx.add_init_script("localStorage.setItem('nc-intro','1')")
        page = await ctx.new_page()
        page.on("pageerror", lambda e: errors.append(str(e)))
        label = f"{57 if mobile else 56} Transport: directions, units and category filters" + (" phone" if mobile else " desktop")
        try:
            await page.goto(url.split("#")[0], wait_until="domcontentloaded")
            await expect(page.locator("#opening")).to_have_count(0, timeout=15000)
            await page.wait_for_function("() => window.__app?.transport?.packet?.flows.length === 123")
            assert not await page.evaluate("__app.transport.on")
            assert await page.evaluate("""() => {
              const p=__app.transport.packet;
              const rail=p.flows.filter(f=>f.table==='SSB-13300');
              const groups=p.flows.filter(f=>f.scope==='service');
              return rail.length===36 && rail.filter(f=>f.value===0).length===12 &&
                rail.reduce((n,f)=>n+f.value,0)===79642297 &&
                groups.length===4 && __app.transport.mapped().every(f=>f.category!=='rail' && f.scope!=='service');
            }""")
            await page.evaluate("() => __app.selectState('NO-32')")
            await expect(page.locator(".transport-section").filter(has_text="Oslo og Viken").first).to_contain_text("statistical region")
            await expect(page.locator(".transport-section").filter(has_text="Oslo og Viken").first).to_contain_text("58,937,112")
            await page.evaluate("() => __app.selectCity('DK-860',{fly:false})")
            await expect(page.locator("#city-panel .transport-section")).to_contain_text("723,000")
            await expect(page.locator("#city-panel .transport-section")).to_contain_text("whole service")
            await page.evaluate("() => __app.selectCity('NO-3907',{fly:false})")
            await expect(page.locator("#city-panel .transport-section")).to_contain_text("394,025")
            await expect(page.locator("#city-panel .transport-section")).to_contain_text("663,838")
            await page.evaluate("() => __app.selectState('NO-03')")
            await expect(page.locator(".cross-border-regional").first).to_contain_text("13,263")
            await expect(page.locator(".cross-border-regional").first).to_contain_text("All 48 regional relationships")
            await page.evaluate("() => __app.selectCity('DK-185',{fly:false})")
            section = page.locator("#city-panel .transport-section")
            await expect(section).to_contain_text("1,146,000")
            await expect(section).to_contain_text("1,127,000")
            await expect(section).to_contain_text("no map line")
            await expect(section).to_contain_text("Statistics Denmark")
            await expect(section).to_contain_text("published in thousands")
            # Exercise the additive contract without introducing fictitious production observations.
            assert await page.evaluate("""async () => {
              const {describeFlow, relatedFlows, mapped} = await import('/js/ext/transport/index.js');
              const f = {origin:'region:A',destination:'region:B',directed:false,category:'rail',table:'example',unit:'passengers'};
              const p = {period:'2024',tables:{example:{publisher:'Example publisher',period:'2023',unit_scale:1}},
                nodes:{'region:A':{kind:'region',state:'NO-03',x:1,y:2},'region:B':{kind:'region',state:'NO-11',x:3,y:4}},
                flows:[f]};
              const d=describeFlow(p,f);
              return d.publisher==='Example publisher' && d.period==='2023' &&
                d.directionLabel==='direction not specified' && d.precision==='' &&
                relatedFlows(p,'NO-03','region').length===1 && relatedFlows(p,'NO-03').length===0 &&
                mapped(p,'rail').length===0;
            }""")
            assert await page.evaluate("() => __app.transport.mapped().every(f => f.table !== 'FLYV34' && !f.id.startsWith('SKIB31:10205:'))")
            await section.locator("select").select_option("freight")
            await expect(section.locator("li:visible")).to_have_count(0)
            await expect(section.locator("[data-transport-empty]")).to_be_visible()
            await page.evaluate("() => __app.selectCity('DK-217',{fly:false})")
            await expect(section.locator("li:visible")).to_contain_text("4,890,000")
            await expect(section.locator("li:visible")).to_contain_text("tonnes")
            await section.locator("select").select_option("ferry")
            await expect(section.locator("li:visible")).to_contain_text("6,419,000")
            await expect(section.locator("li:visible")).to_contain_text("both directions")
            await section.get_by_role("button", name="Show transport connections").click()
            assert await page.evaluate("__app.transport.on")
            assert await page.evaluate("() => __app.transport.mapped().every(f => f.category === 'ferry')")
            await section.locator('li:visible [data-transport-city="SE-1283"]').click()
            assert await page.evaluate("__app.state.selectedCity.id") == "SE-1283"
            ok(label, True, "Published aviation and ferry values, no fabricated airport routes, category filtering and navigation")
        except Exception as error:
            ok(label, False, str(error))
        finally:
            await ctx.close()
