from pathlib import Path
from playwright.async_api import expect
async def run(browser,url,ok,errors,out):
    observations=[]
    try:
        for mobile in (False,True):
            ctx=await browser.new_context(viewport={"width":390 if mobile else 1440,"height":844 if mobile else 900},is_mobile=mobile,has_touch=mobile)
            page=await ctx.new_page()
            page.on("pageerror",lambda e:errors.append("Territory map: "+str(e)))
            try:
                await page.goto(url.split("?")[0].split("#")[0].rstrip("/")+"/territories/")
                await expect(page.locator("#name")).to_have_text("Svalbard")
                await expect(page.locator("#population")).to_contain_text("2,904")
                await expect(page.locator(".map-land")).to_have_count(1)
                initial=await page.locator("#territory-map").get_attribute("viewBox")
                await page.locator("#zoom-in").click()
                assert await page.locator("#territory-map").get_attribute("viewBox")!=initial
                await page.locator("#fit").click()
                await expect(page.locator("#territory-map")).to_have_attribute("viewBox",initial)
                await page.select_option("#territory","territory:GL")
                await expect(page.locator("#population")).to_contain_text("56,740")
                await page.locator("#place-search").fill("Nuuk")
                await page.locator("#places").get_by_role("button",name="Nuuk",exact=True).click()
                await expect(page.locator("#place-detail")).to_contain_text("Nuuk")
                assert "place=" in page.url
                await page.reload()
                await expect(page.locator("#place-detail")).to_contain_text("Nuuk")
                await page.select_option("#territory","territory:NO-JM")
                await expect(page.locator("#population")).to_contain_text("No published population")
                await page.go_back()
                await expect(page.locator("#place-detail")).to_contain_text("Nuuk")
                await page.select_option("#territory","territory:FO")
                await expect(page.locator("#population")).to_contain_text("54,981")
                assert await page.evaluate("()=>document.documentElement.scrollWidth<=innerWidth")
                await page.screenshot(path=str(Path(out)/("territories-phone.png" if mobile else "territories-desktop.png")),full_page=True)
                observations.append("phone" if mobile else "desktop")
            finally: await ctx.close()
        ok("82 North Atlantic navigation, independent population domains and shareable location",len(observations)==2,observations)
    except Exception as e:
        ok("82 North Atlantic navigation, independent population domains and shareable location",False,{"completed":observations,"error":str(e)})
