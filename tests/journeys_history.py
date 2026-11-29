"""History restoration across selected geography, scope, reports and collapsed inspector."""
from playwright.async_api import expect

async def run(browser,url,ok,errors,out):
    ctx=await browser.new_context(viewport={"width":1440,"height":900},reduced_motion="reduce")
    await ctx.add_init_script("localStorage.setItem('nc-intro','1')")
    page=await ctx.new_page()
    page.on("pageerror",lambda e:errors.append("History: "+str(e)))
    label="80 Browser history, shared scope/report, selected municipality and collapsed inspector"
    observed={}
    async def hash_has(key,value):
        await page.wait_for_function("([key,value])=>new URLSearchParams(location.hash.slice(1)).get(key)===value",arg=[key,value],timeout=15000)
    try:
        await page.goto(url.split("#")[0],wait_until="domcontentloaded")
        await expect(page.locator("#opening")).to_have_count(0,timeout=15000)
        await page.wait_for_function("()=>window.__app?.explore")
        await page.evaluate("()=>{__app.selectCity('NO-0301',{fly:false});__app.setLens('density');__app.hash.flush()}")
        await page.locator('#city-panel [data-cptab="Society"]').click()
        await hash_has("panel-tab","Society")
        await page.locator("#city-panel .cp-collapse").click()
        await hash_has("panel-collapsed","1")
        await expect(page.locator("#city-panel")).to_be_hidden()
        collapsed_url=page.url
        await page.go_back()
        await expect(page.locator("#city-panel")).to_be_visible()
        await expect(page.locator('#city-panel [data-cptab="Society"]')).to_have_attribute("aria-selected","true")
        await page.go_forward()
        await expect(page.locator("#city-panel")).to_be_hidden()
        assert await page.evaluate("()=>__app.state.selectedCity.id")== "NO-0301"
        await page.reload(wait_until="domcontentloaded")
        await expect(page.locator("#opening")).to_have_count(0,timeout=15000)
        await expect(page.locator("#btn-inspector")).to_be_visible()
        await expect(page.locator("#city-panel")).to_be_hidden()
        assert await page.evaluate("()=>__app.state.selectedCity.id")== "NO-0301"
        await page.locator("#btn-inspector").click()
        await hash_has("panel-collapsed",None)
        await page.select_option("#hud-scope","NO")
        await hash_has("hud","NO")
        await page.locator('#yields [data-report="food"]').click()
        await expect(page.locator("#yield-report")).to_be_visible()
        await page.locator("#yr-tab-metros").click()
        await page.wait_for_function("()=>new URLSearchParams(location.hash.slice(1)).get('report')?.startsWith('food:metros:')")
        report_url=page.url
        await page.locator("#yield-report .yr-close").click()
        await hash_has("report",None)
        await page.go_back()
        await expect(page.locator("#yield-report")).to_be_visible()
        await expect(page.locator("#yr-tab-metros")).to_have_attribute("aria-selected","true")
        assert await page.locator("#hud-scope").input_value()=="NO"
        await page.go_forward()
        await expect(page.locator("#yield-report")).to_be_hidden()
        await page.goto(report_url,wait_until="domcontentloaded")
        await expect(page.locator("#yield-report")).to_be_visible(timeout=15000)
        await expect(page.locator("#yr-tab-metros")).to_have_attribute("aria-selected","true")
        assert await page.locator("#hud-scope").input_value()=="NO"
        observed={"collapsed":collapsed_url,"report":report_url}
        ok(label,True,observed)
    except Exception as e:
        ok(label,False,{"observations":observed,"error":str(e)})
    finally:
        await ctx.close()
