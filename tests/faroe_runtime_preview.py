"""Accept the separately generated Faroese overlay in a disposable checkout."""
import asyncio
import json
import os
import sys
from pathlib import Path
from playwright.async_api import async_playwright, expect
from journeys_territories import run

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "tests/results/faroe-runtime-preview"
URL = "http://127.0.0.1:8765/"
OFFICIAL = "torshavn-official-candidate.json"
WATER = "torshavn.json"

async def fallback(browser, blocked):
    ctx = await browser.new_context(viewport={"width": 1440, "height": 900})
    try:
        page = await ctx.new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        await page.route("**/data/territory-detail/" + blocked,
                         lambda route: route.fulfill(status=503, body="Unavailable"))
        await page.goto(URL + "territories/?entity=territory%3AFO&place=ne-place%3A1159146943")
        panel = page.locator("#city-panel")
        await expect(panel.locator(".cp-name")).to_have_text("Tórshavn", timeout=30000)
        await page.wait_for_function("()=>!__app.cam.moving")
        await panel.get_by_role("button",name="Explore detailed 2 km view").click()
        await page.wait_for_function("name=>__app.territories.detailStats().failed.includes(name)", arg=blocked, timeout=30000)
        if blocked == OFFICIAL:
            await page.wait_for_function("()=>__app.territories.detailStats().packets.includes('torshavn.json')")
        stats = await page.evaluate("()=>__app.territories.detailStats()")
        assert OFFICIAL not in stats["drawn"] and OFFICIAL not in stats["packets"], stats
        assert not errors, errors
        if blocked == WATER:
            assert OFFICIAL not in stats["pending"], stats
        return {"blocked": blocked, "stats": stats}
    finally:
        await ctx.close()

async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    os.environ["SAMVEV_FAROE_RUNTIME_PREVIEW"] = "1"
    results, errors = [], []
    def ok(name, cond, detail=""):
        results.append({"name": name, "pass": bool(cond), "detail": detail})
    async with async_playwright() as p:
        browser = await p.chromium.launch(args=["--no-sandbox","--use-gl=swiftshader","--enable-unsafe-swiftshader"])
        try:
            await run(browser, URL, ok, errors, OUT)
            assert len(results) == 1 and results[0]["pass"] and not errors, (results, errors)
            page = await browser.new_page()
            await page.goto(URL + "data/territory-detail/sources.html")
            await expect(page.get_by_text("Data from the Faroese Environment Agency, Umhvørvisstovan:", exact=True)).to_be_visible()
            for name in ("Oyggjar", "Vegir 1.999 og undir", "Bygningar"):
                await expect(page.get_by_text(name + " — downloaded", exact=False)).to_be_visible()
            await expect(page.get_by_role("link", name="Source terms")).to_have_attribute("href","https://www.foroyakort.fo/um-foeroyakort/terms-and-conditions-in-english")
            await page.close()
            failures = [await fallback(browser, name) for name in (OFFICIAL,WATER)]
            (OUT / "acceptance.json").write_text(json.dumps({"results":results,"fallbacks":failures}, indent=2))
        finally:
            await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
