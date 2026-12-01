"""Atlas controls and visual identity on desktop and phone."""
from playwright.async_api import expect

async def run(browser,url,ok,errors,out):
    for mobile in (False,True):
        label=f"{59 if mobile else 58} Atlas layout, map layers and copy"
        ctx=await browser.new_context(viewport={"width":390 if mobile else 1440,"height":900},
                                      is_mobile=mobile,has_touch=mobile,reduced_motion="reduce")
        page=await ctx.new_page()
        page.on("pageerror",lambda error: errors.append(str(error)))
        try:
            await ctx.add_init_script("localStorage.setItem('nc-intro','1')")
            await page.goto(url.split("#")[0],wait_until="domcontentloaded")
            await expect(page.locator("#opening")).to_have_count(0,timeout=15000)
            await page.wait_for_function("() => __app?.mapArt?.model?.wonders?.length > 0")
            mm=page.locator("#btn-minimap")
            await expect(mm).to_be_visible()
            if mobile:
                nav = page.locator("#mobile-nav")
                more = nav.locator("#mobile-more")
                secondary = nav.locator("#mobile-more-items")
                await expect(nav.get_by_role("button", name="Open Simulation Lab")).to_be_visible(timeout=30000)
                await expect(secondary.locator("button")).to_have_count(3)
                for width in (320,390,430):
                    await page.set_viewport_size({"width":width,"height":844})
                    fit=await nav.evaluate("""el=>{
                        const buttons=[...el.querySelectorAll(":scope > button")], bounds=el.getBoundingClientRect();
                        return buttons.length===5 && buttons.every((b,i)=>{
                            const r=b.getBoundingClientRect(), text=document.createRange();
                            text.selectNodeContents(b.lastChild); const t=text.getBoundingClientRect();
                            return r.width>=44 && r.height>=44 && r.left>=bounds.left && r.right<=bounds.right &&
                                t.left>=r.left-1 && t.right<=r.right+1 && (!i || buttons[i-1].getBoundingClientRect().right<=r.left+1);
                        });
                    }""")
                    assert fit, f"Primary mobile navigation overlaps at {width}px"
                    await more.click()
                    await expect(secondary).to_be_visible()
                    await expect(more).to_have_attribute("aria-expanded","true")
                    assert await secondary.evaluate("el=>[...el.querySelectorAll('button')].every(b=>b.getBoundingClientRect().height>=44)")
                    await more.focus()
                    await page.keyboard.press("Tab")
                    await expect(secondary.locator("button").first).to_be_focused()
                    await page.keyboard.press("Escape")
                    await expect(secondary).to_be_hidden()
                    await expect(more).to_be_focused()
                await page.set_viewport_size({"width":390,"height":900})
                await more.click()
                await page.screenshot(path=str(out / "atlas-phone-navigation.png"))
                await secondary.locator('[data-mnav="almanac"]').click()
                await expect(page.locator("#pedia")).to_be_visible()
                await expect(secondary).to_be_hidden()
                await page.locator("#pedia [data-close]").first.click()
                await expect(page.locator("#pedia")).to_be_hidden()
                await expect(more).to_be_focused()
                await expect(page.locator("#minimap-wrap")).to_be_hidden()
                await expect(mm).to_have_attribute("aria-expanded","false")
                await mm.click()
            await expect(page.locator("#minimap-wrap")).to_be_visible()
            if mobile:
                await page.set_viewport_size({"width":320,"height":574})
                assert await page.locator("#minimap").evaluate("el=>{const r=el.getBoundingClientRect();return r.width<=112.1 && r.height<=112.1 && r.width>0 && r.height>0}")
                await page.set_viewport_size({"width":390,"height":900})
            else:
                await page.set_viewport_size({"width":390,"height":900})
                await expect(page.locator("#minimap-wrap")).to_be_hidden()
                await page.set_viewport_size({"width":1440,"height":900})
                await expect(page.locator("#minimap-wrap")).to_be_visible()
            await mm.click()
            await expect(page.locator("#minimap-wrap")).to_be_hidden()
            await mm.click()
            await expect(page.locator("#minimap-wrap")).to_be_visible()
            await mm.click()
            layers=page.locator("#btn-maplayers-mobile" if mobile else "#btn-maplayers")
            await layers.click()
            resource=page.locator('[data-toggle="resources"]')
            await expect(resource).to_have_attribute("aria-checked","true")
            await resource.click()
            await expect(resource).to_have_attribute("aria-checked","false")
            assert await page.evaluate("() => !__app.state.showResources")
            await resource.focus()
            await page.keyboard.press("Enter")
            await expect(resource).to_have_attribute("aria-checked","true")
            await expect(resource).to_be_focused()
            assert await page.evaluate("() => __app.state.showResources")
            wonder=page.locator('[data-toggle="wonders"]')
            await expect(wonder).to_have_attribute("aria-checked","false")
            await wonder.click()
            await expect(wonder).to_have_attribute("aria-checked","true")
            assert await page.evaluate("__app.mapArt.layers.find(l=>l.id==='wonders').visible()")
            await wonder.click()
            assert not await page.evaluate("__app.mapArt.layers.find(l=>l.id==='wonders').visible()")
            await layers.click()
            # Exercise the picker itself rather than invoking setLens for every test.
            opener = page.locator("#mobile-nav [data-mnav='lenses']" if mobile else "#btn-lenses")
            await opener.click()
            picker = page.locator("#lens-picker")
            await expect(picker).to_be_visible()
            assert await picker.evaluate("""el => {
                const body = el.querySelector('.lp-body');
                const groups = [...body.querySelectorAll('.lp-group')].filter(g => g.getClientRects().length);
                const tiles = [...body.querySelectorAll('.lp-tile')].filter(t => t.getClientRects().length);
                const b = body.getBoundingClientRect();
                return groups.length >= 1 && body.scrollWidth <= body.clientWidth + 1
                    && groups.every(g => {
                        const r = g.getBoundingClientRect();
                        return Math.abs(r.left - groups[0].getBoundingClientRect().left) <= 1
                            && r.right <= b.right + 1;
                    })
                    && tiles.every(t => t.scrollWidth <= t.clientWidth + 1);
            }"""), "Lens picker categories or labels overflow horizontally"
            assert await picker.locator(".lp-tile").count() == await page.evaluate("__app.data.lenses.lenses.length + 1")
            if mobile:
                category=picker.locator("#lp-category-select")
                await expect(category).to_be_visible()
                await expect(picker.locator(".lp-group:visible")).to_have_count(1)
                for width,height in ((320,574),(390,900)):
                    await page.set_viewport_size({"width":width,"height":height})
                    await category.select_option(index=1)
                    await expect(picker.locator(".lp-group:visible")).to_have_count(1)
                    assert await picker.locator(".lp-body").evaluate("e=>e.scrollWidth<=e.clientWidth+1")
                await category.select_option(index=2)
                await expect(picker.locator(".lp-group:visible")).to_have_count(1)
            else:
                await expect(picker.locator("#lp-category-select")).to_be_hidden()
                assert await picker.locator(".lp-group:visible").count()>1
            await page.screenshot(path=str(out / f"atlas-{'phone' if mobile else 'desktop'}-lenses.png"))
            tile = picker.locator(".lp-tile[data-id]:not([data-id='']):visible").first
            lid = await tile.get_attribute("data-id")
            await tile.click()
            await expect(picker).to_be_hidden()
            assert await page.evaluate("__app.state.lens?.id") == lid
            await page.evaluate("() => __app.setLens(null)")
            await page.evaluate("() => __app.selectCity('NO-3205',{fly:false})")
            panel=page.locator("#city-panel")
            await expect(panel).to_be_visible()
            await panel.locator('[data-cptab="Overview"]').click()
            await expect(panel.locator(".standout li b").first).to_be_visible()
            assert await panel.locator(".standout li b").evaluate_all("nodes=>nodes.every(n=>!/^\\p{Ll}/u.test(n.textContent))")
            assert await panel.locator(".ctype").evaluate("e=>getComputedStyle(e).boxShadow==='none' && getComputedStyle(e).backgroundImage==='none'")
            await panel.locator('[data-cptab="Society"]').click()
            await panel.locator(".cp-collapse").click()
            await expect(panel).to_be_hidden()
            restore=page.locator("#btn-inspector")
            await expect(restore).to_be_visible()
            assert await page.evaluate("__app.state.selectedCity.id")=="NO-3205"
            await page.screenshot(path=str(out / f"atlas-{'phone' if mobile else 'desktop'}-collapsed.png"))
            await restore.click()
            await expect(panel).to_be_visible()
            await expect(panel.locator('[data-cptab="Society"]')).to_have_attribute("aria-selected","true")
            await panel.locator('[data-cptab="Overview"]').click()
            await page.screenshot(path=str(out / f"atlas-{'phone' if mobile else 'desktop'}-expanded.png"))
            emblem = page.locator("img.brand-emblem")
            await expect(emblem).to_be_visible()
            assert await emblem.evaluate("""img => {
                const favicon = document.querySelector('link[rel="icon"]');
                return img.complete && img.naturalWidth > 0 &&
                    new URL(img.currentSrc).pathname.endsWith('/nordicciv-compass.svg') && img.currentSrc === favicon?.href;
            }"""), "The compass image did not load or does not match the favicon"
            ok(label,True,"minimap, retained selection/tab, Resources and Wonders toggles, lens picker reflow and selection, sentence case, badge and logo")
        except Exception as error:
            ok(label,False,str(error))
        finally:
            await ctx.close()
