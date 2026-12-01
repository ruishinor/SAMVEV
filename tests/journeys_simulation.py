"""Interactive simulation mode, exact fixture results, persistence and map selection."""
from playwright.async_api import expect
import time
import json


async def run(browser, url, ok, errors, out):
    ids = [
        ("s02a-bornholm-ferry-closure", "80 min", "No path in model", "140 min"),
        ("s02a2-oslo-tromso-flight", "120 min", "235 min", "150 min"),
        ("s02a2-oslo-bergen-rail", "390 min", "No path in model", "450 min"),
        ("s02a2-oslo-stockholm-rail", "321 min", "No path in model", "381 min"),
    ]
    for mobile in (False, True):
        label = f"{84 if mobile else 83} Simulation Lab " + ("phone" if mobile else "desktop")
        ctx = await browser.new_context(viewport={"width":390 if mobile else 1440, "height":844 if mobile else 900},
                                        is_mobile=mobile, has_touch=mobile, reduced_motion="reduce")
        await ctx.add_init_script("localStorage.setItem('nc-intro','1')")
        page = await ctx.new_page()
        page.on("pageerror", lambda e: errors.append("simulation: "+str(e)))
        times = []
        try:
            await page.goto(url.split("#")[0], wait_until="domcontentloaded")
            await expect(page.locator("#opening")).to_have_count(0, timeout=30000)
            await page.wait_for_function("() => !!window.__app?.simulation")
            assert await page.evaluate("!__app.simulation.active")
            opener = page.locator("#mobile-nav").get_by_role("button", name="Open Simulation Lab") if mobile else page.locator("#btn-simulation")
            await opener.click()
            dock = page.get_by_role("region", name="Simulation Lab")
            await expect(dock).to_be_visible()
            if mobile:
                for width in (320, 390, 430):
                    await page.set_viewport_size({"width":width,"height":844})
                    nav = dock.locator(".simulation-workspaces")
                    await expect(nav).to_be_visible()
                    layout = await nav.evaluate("""nav => {
                        const buttons = [...nav.querySelectorAll('button')];
                        return {count:buttons.length,columns:getComputedStyle(nav).gridTemplateColumns.split(' ').length,
                            fits:buttons.every(b=>b.scrollWidth<=b.clientWidth+1 && b.getBoundingClientRect().height>=44 &&
                                getComputedStyle(b).overflowWrap==='normal'),
                            overflow:nav.scrollWidth>nav.clientWidth+1};
                    }""")
                    assert layout == {"count":4,"columns":2,"fits":True,"overflow":False}, (width,layout)
                    area = await dock.evaluate("""el => {
                        const h=el.querySelector('header').getBoundingClientRect(), s=el.querySelector('.simulation-scroll');
                        const r=s.getBoundingClientRect();
                        return {separate:r.top>=h.bottom, height:s.clientHeight, scroll:getComputedStyle(s).overflowY};
                    }""")
                    assert area['separate'] and area['height']>=120 and area['scroll']=='auto', (width,area)
                await page.set_viewport_size({"width":390,"height":844})
            async def view(key):
                control=dock.locator(f'[data-sim-view="{key}"]')
                await control.click()
                await expect(control).to_have_attribute("aria-pressed","true")
                if key=="experiments":
                    await expect(dock.locator(".simulation-advanced")).to_be_visible()
                    await expect(dock.locator('[data-sim-view-panel="guided"]')).to_be_hidden()
                else:
                    await expect(dock.locator(f'[data-sim-view-panel="{key}"]')).to_be_visible()
                    await expect(dock.locator(".simulation-advanced")).to_be_hidden()
            for ident, baseline, closed, limited in ids:
                t = time.perf_counter()
                await dock.locator("select").first.select_option(ident)
                await page.wait_for_function("id => __app.simulation.state?.scenario_id === id", arg=ident)
                times.append(round((time.perf_counter()-t)*1000, 1))
                await view("guided")
                await expect(dock).to_contain_text(baseline+" → "+baseline)
                assert await dock.locator('.simulation-comparison').evaluate("e => e.previousElementSibling?.classList.contains('simulation-actions')"), 'Comparison must immediately follow the primary controls'
                if ident == "s02a2-oslo-bergen-rail":
                    await expect(dock).to_contain_text("published scheduled service pattern")
                    before = await page.evaluate("__app.simulation.result")
                    assert await page.evaluate("Object.keys(__app.simulation.routeGeometry.edges).length") == 2
                    toggle = dock.get_by_role("button", name="Schematic view")
                    await toggle.click()
                    await expect(toggle).to_have_attribute("aria-pressed", "true")
                    assert await page.evaluate("__app.simulation.routeGeometry") is None
                    await toggle.click()
                    await expect(toggle).to_have_attribute("aria-pressed", "false")
                    assert await page.evaluate("__app.simulation.result") == before
                    await dock.get_by_role("button", name="Frame map").click()
                    await page.wait_for_function("() => !__app.cam.moving")
                    pos = await page.evaluate("""() => {
                        const g=__app.simulation.routeGeometry, cam=__app.cam, area=__app.visibleArea();
                        const screen=p=>cam.toScreenSurface(p.x,p.y);
                        const nodes=Object.values(g.anchors).map(screen);
                        const pts=g.edges['rail:oslo-geilo'].map(screen);
                        const chord=[pts[0],pts.at(-1)], [a,b]=chord, dx=b[0]-a[0],dy=b[1]-a[1];
                        const distance=p=>{const t=Math.max(0,Math.min(1,((p[0]-a[0])*dx+(p[1]-a[1])*dy)/(dx*dx+dy*dy)));return Math.hypot(p[0]-a[0]-t*dx,p[1]-a[1]-t*dy);};
                        const candidates=pts.filter(p=>p[0]>area.x0+18&&p[0]<area.x1-18&&p[1]>area.y0+18&&p[1]<area.y1-18&&nodes.every(n=>Math.hypot(n[0]-p[0],n[1]-p[1])>22));
                        candidates.sort((a,b)=>distance(b)-distance(a));
                        return candidates[0]||null;
                    }""")
                    assert pos, "No visible rail shape point"
                    if mobile:
                        await page.touchscreen.tap(*pos)
                    else:
                        await page.mouse.click(*pos)
                    await page.wait_for_function("() => __app.simulation.selection?.id === 'rail:oslo-geilo'")
                    await expect(dock).to_contain_text("Published scheduled service pattern; visual only")
                    await page.screenshot(path=str(out / ("rail-route-mobile.png" if mobile else "rail-route-desktop.png")))
                    await view("experiments")
                    timed_rail = dock.locator(".simulation-timed")
                    await timed_rail.locator("summary").first.click()
                    await timed_rail.get_by_role("button", name="Run timed experiment").click()
                    freight = timed_rail.locator(".simulation-freight")
                    await freight.locator("summary").first.click()
                    state_before_freight = await page.evaluate("__app.simulation.state")
                    timed_before_freight = await page.evaluate("__app.simulation.timedExperiment")
                    await freight.get_by_role("button", name="Run freight backlog comparison").click()
                    await expect(freight.locator("[data-freight-output]")).to_contain_text("Conservation:")
                    await expect(freight.locator("[data-freight-output]")).to_contain_text("Awaiting dispatch at horizon")
                    assert await page.evaluate("__app.simulation.state") == state_before_freight
                    assert await page.evaluate("__app.simulation.timedExperiment") == timed_before_freight
                    await page.screenshot(path=str(out / ("freight-mobile.png" if mobile else "freight-desktop.png")))
                    await timed_rail.get_by_role("button", name="Run timed experiment").click()
                    await expect(freight.locator("[data-freight-output]")).to_be_empty()
                    await freight.locator("summary").first.click()
                    await timed_rail.locator("summary").first.click()
                else:
                    assert await page.evaluate("__app.simulation.routeGeometry") is None
                await view("guided")
                await dock.locator('[data-sim-action="close"]').click()
                await expect(dock).to_contain_text(baseline+" → "+closed)
                assert await page.evaluate("__app.simulation.state.phase") == "closed"
                await expect(dock.locator("[data-simulation-consequence]")).to_contain_text("selected destinations reachable")
                await expect(dock.locator("[data-simulation-legend]")).to_contain_text("new path segment")
                if ident == "s02a2-oslo-tromso-flight":
                    await expect(dock.locator("[data-simulation-path-outcome]").filter(has_text="Different path")).to_contain_text("+115 min")
                else:
                    await expect(dock.locator("[data-simulation-path-outcome]").filter(has_text="No path in selected network")).to_have_count(1)
                await dock.locator('[data-sim-action="limited_service"]').click()
                await expect(dock).to_contain_text(baseline+" → "+limited)
                await view("history")
                await dock.get_by_role("button", name="Save locally").click()
                await expect(dock.get_by_role("status").first).to_contain_text("saved")
                await view("guided")
                await dock.locator('[data-sim-action="restore"]').click()
                await expect(dock).to_contain_text(baseline+" → "+baseline)
                await view("history")
                await dock.get_by_role("button", name="Load saved").click()
                await expect(dock).to_contain_text(baseline+" → "+limited)
                await dock.get_by_role("button", name="Replay", exact=True).click()
                assert await page.evaluate("__app.simulation.state.phase") == "limited"
                assert await page.evaluate("__app.simulation.replay.phase") == "baseline"
                await expect(dock).to_contain_text(baseline+" → "+baseline)
                await dock.get_by_role("button", name="Step", exact=True).press("Enter")
                assert await page.evaluate("__app.simulation.replay.phase") == "closed"
                await expect(dock).to_contain_text(baseline+" → "+closed)
                await dock.get_by_role("button", name="Play", exact=True).click()
                await page.wait_for_function("() => __app.simulation.replay?.phase === 'limited'")
                await expect(dock).to_contain_text(baseline+" → "+limited)
                await dock.get_by_role("button", name="Replay from start").click()
                await dock.get_by_role("button", name="Play", exact=True).click()
                await dock.get_by_role("button", name="Pause", exact=True).click()
                assert await page.evaluate("!__app.simulation.replay.playing")
                await dock.get_by_role("button", name="Return to current scenario").click()
                assert await page.evaluate("__app.simulation.replay") is None
                assert await page.evaluate("__app.simulation.state.phase") == "limited"
                await dock.locator('[data-sim-action="restart"]').click()
                await expect(dock).to_contain_text(baseline+" → "+baseline)
                assert await page.evaluate("__app.simulation.state.step") == 0
                if ident == "s02a2-oslo-stockholm-rail":
                    await view("experiments")
                    passenger = dock.locator(".simulation-passenger")
                    await passenger.locator("summary").first.click()
                    await expect(passenger).to_contain_text("No verified aviation alternative")
                    await expect(passenger.locator("[data-passenger-output]")).to_contain_text("Alternative-path dispatches: 0 → 0")
                    snapshot = await page.evaluate("__app.simulation.state")
                    await passenger.locator('[data-passenger-field="demand"]').fill("0")
                    await passenger.get_by_role("button", name="Apply passenger assumptions").click()
                    await expect(passenger.locator("[data-passenger-output]")).to_contain_text("New passengers: 0")
                    assert await page.evaluate("__app.simulation.state") == snapshot
                    async with page.expect_download() as downloaded:
                        await passenger.get_by_role("button", name="Export passenger assumptions").click()
                    download = await downloaded.value
                    saved = await download.path()
                    await passenger.locator('[data-passenger-field="demand"]').fill("3")
                    await passenger.get_by_role("button", name="Apply passenger assumptions").click()
                    await passenger.locator("[data-passenger-import]").set_input_files(str(saved))
                    await expect(passenger.locator("[data-passenger-status]")).to_contain_text("Passenger assumptions imported")
                    await expect(passenger.locator('[data-passenger-field="demand"]')).to_have_value("0")
                    await expect(passenger.locator("[data-passenger-output]")).to_contain_text("imported passenger schedule")
                    await passenger.locator("[data-passenger-import]").set_input_files({"name":"invalid.json","mimeType":"application/json","buffer":b"{}"})
                    await expect(passenger.locator("[data-passenger-status]")).to_contain_text("incompatible passenger definition")
                    await expect(passenger.locator("[data-passenger-output]")).to_contain_text("New passengers: 0")
                    assert await page.evaluate("__app.simulation.state") == snapshot
                    await passenger.locator("summary").first.click()
                    multi = dock.locator(".simulation-passenger-multimodal")
                    await multi.locator("summary").first.click()
                    await expect(multi.locator("[data-passenger-output]")).to_contain_text("Normal path: 217 min")
                    await multi.get_by_text("Inspect shared capacity and competing occupancy", exact=True).click()
                    await multi.get_by_role("button", name="Show selected period on map").click()
                    assert (await page.evaluate("__app.simulation.passengerPreview")).get("period") == 1
                    assert await page.evaluate("__app.simulation.state") == snapshot
                    await multi.get_by_role("button", name="Return to guided map").click()
                    assert await page.evaluate("__app.simulation.passengerPreview") is None
                    await multi.locator("summary").first.click()
            await view("experiments")
            exp = dock.locator(".simulation-experiment")
            await exp.locator("summary").click()
            await exp.locator('[data-experiment-field="threshold_min"]').fill("1440")
            await exp.get_by_role("button", name="Run experiment").click()
            await expect(exp.locator("[data-experiment-output]")).to_contain_text("Unmet units: 0 baseline → 20 intervention")
            await exp.get_by_role("button", name="Save experiment").click()
            await expect(exp.locator("[data-experiment-status]")).to_contain_text("saved")
            await exp.locator('[data-experiment-field="demand"]').fill("0")
            await exp.get_by_role("button", name="Load experiment").click()
            await expect(exp.locator('[data-experiment-field="demand"]')).to_have_value("10")
            await exp.locator("[data-experiment-preview]").select_option("3")
            assert await page.evaluate("__app.simulation.experimentPreview.phase") == "closed"
            await expect(dock.locator("[data-simulation-preview-notice]")).to_contain_text("Map only: experiment period 3")
            assert await page.evaluate("__app.simulation.state.phase") == "baseline"
            await exp.locator("[data-experiment-preview]").select_option("")
            assert await page.evaluate("__app.simulation.experimentPreview") is None
            await expect(dock.locator("[data-simulation-preview-notice]")).to_have_count(0)
            await exp.locator("summary").click()
            await view("guided")
            await dock.get_by_role("button", name="Frame map").click()
            await page.wait_for_function("() => !__app.cam.moving")
            if not mobile:
                pos = await page.evaluate("() => {const p=__app.simulation.positions['station:oslo-s']; return __app.cam.toScreenSurface(p.x,p.y)}")
                await page.mouse.click(*pos)
                await page.wait_for_function("() => __app.simulation.selection?.id === 'station:oslo-s'")
            await page.screenshot(path=str(out / ("simulation-mobile.png" if mobile else "simulation-desktop.png")))
            await view("sources")
            await expect(dock.get_by_text("Sources and assumptions",exact=True)).to_be_visible()
            await view("guided")
            for ident, baseline, limited in [
                ("s04-hirtshals-ferries", "225 min", "285 min"),
                ("s04-frederikshavn-gothenburg", "210 min", "270 min"),
                ("s04-oresund-ferry", "20 min", "80 min"),
            ]:
                await dock.locator("select").first.select_option(ident)
                await page.wait_for_function("id => __app.simulation.state?.scenario_id === id", arg=ident)
                await expect(dock).to_contain_text(baseline+" → "+baseline)
                await dock.locator('[data-sim-action="close"]').click()
                await expect(dock).to_contain_text(baseline+" → No path in model")
                await dock.locator('[data-sim-action="limited_service"]').click()
                await expect(dock).to_contain_text(baseline+" → "+limited)
            await dock.locator("select").first.select_option("s04-hirtshals-ferries")
            await page.wait_for_function("() => __app.simulation.state?.scenario_id === 's04-hirtshals-ferries'")
            assert await page.evaluate("__app.simulation.state.phase") == "limited"
            await view("experiments")
            service = dock.locator(".simulation-service-function")
            await service.locator("summary").first.click()
            snapshot = await page.evaluate("__app.simulation.state")
            await expect(service.locator("[data-function-output]")).to_contain_text("Provision: 40 · threshold not met.")
            await service.locator('[data-function-field="disruption"]').fill("0")
            await service.get_by_role("button", name="Apply service assumptions").click()
            await expect(service.locator("[data-function-output]")).to_contain_text("Provision: 0 · threshold not met.")
            await service.locator('[data-function-field="demand"]').fill("")
            await service.get_by_role("button", name="Apply service assumptions").click()
            await expect(service.locator("[data-function-output]")).to_contain_text("Unserved demand: Unknown")
            await service.get_by_text("Published transport context (not model inputs)", exact=True).click()
            await expect(service).to_contain_text("723,000 passenger movements")
            assert await page.evaluate("__app.simulation.state") == snapshot
            await page.screenshot(path=str(out / ("service-function-mobile.png" if mobile else "service-function-desktop.png")))
            await service.locator("summary").first.click()
            continuity = dock.locator(".simulation-synthetic-continuity")
            await continuity.locator("summary").first.click()
            await expect(continuity.locator("[data-continuity-output]")).to_contain_text("0 baseline → 25 intervention")
            await expect(continuity.locator("[data-continuity-applied]")).to_contain_text("Initial abstract input stock: 20")
            await expect(continuity.locator("[data-continuity-output]")).to_contain_text("Threshold met → not met")
            await continuity.locator('[data-continuity-field="initial_stock"]').fill("1000")
            await expect(continuity.locator("[data-continuity-status]")).to_contain_text("Inputs changed")
            await expect(continuity.locator("[data-continuity-applied]")).to_contain_text("Initial abstract input stock: 20")
            await continuity.get_by_role("button", name="Run fictional continuity comparison").click()
            await expect(continuity.locator("[data-continuity-output]")).to_contain_text("0 baseline → 0 intervention")
            await expect(continuity.locator("[data-continuity-applied]")).to_contain_text("Initial abstract input stock: 1000")
            await continuity.locator('[data-continuity-field="initial_stock"]').fill("")
            await continuity.get_by_role("button", name="Run fictional continuity comparison").click()
            await expect(continuity.locator("[data-continuity-status]")).to_contain_text("Previous results remain unchanged")
            await expect(continuity.locator("[data-continuity-applied]")).to_contain_text("Initial abstract input stock: 1000")
            assert await page.evaluate("__app.simulation.state") == snapshot
            await continuity.locator("summary").first.click()
            network = dock.locator(".simulation-network").first
            await network.locator("summary").first.click()
            await network.locator('[data-network-field="threshold"]').fill("210")
            await network.get_by_role("button", name="Calculate network comparison").click()
            assert await page.evaluate("__app.simulation.networkAnalysis.failures.length") == 2
            await expect(network.locator("[data-network-output]")).to_contain_text("Threshold sensitivity")
            allocation = dock.locator(".simulation-network").nth(1)
            await allocation.locator("summary").first.click()
            await allocation.locator('[data-network-field="threshold_min"]').fill("1440")
            await allocation.get_by_role("button", name="Run allocation").click()
            assert await page.evaluate("__app.simulation.allocation.baseline.rows[0].allocations.map(d=>d.delivered)") == [10,5]
            assert await page.evaluate("__app.simulation.allocation.intervention.rows[1].allocations.map(d=>d.delivered)") == [0,10]
            await allocation.locator("[data-allocation-period]").select_option("2")
            await expect(allocation.locator("[data-allocation-output]")).to_contain_text("Shared budget: 10/15 used.")
            await allocation.get_by_role("button", name="Save allocation").click()
            await expect(allocation.locator("[data-allocation-status]")).to_contain_text("saved")
            await allocation.locator('[data-network-field="source_budget"]').fill("0")
            await allocation.get_by_role("button", name="Load allocation").click()
            await expect(allocation.locator('[data-network-field="source_budget"]')).to_have_value("15")
            # Keep unapplied values, including blank inputs, and calculated outcomes separate.
            await allocation.locator('[data-network-field="source_budget"]').fill("12")
            await network.locator('[data-network-field="threshold"]').fill("199")
            before = await page.evaluate("__app.simulation.allocation")
            await view("guided")
            edge = dock.locator('[data-sim-focus^="edge:"]').first
            await edge.click()
            await expect(edge).to_be_focused()
            await expect(allocation.locator('[data-network-field="source_budget"]')).to_have_value("12")
            assert await page.evaluate("__app.simulation.allocation") == before
            await dock.locator('[data-sim-action="restore"]').click()
            await expect(allocation.locator('[data-network-field="source_budget"]')).to_have_value("12")
            await expect(network.locator('[data-network-field="threshold"]')).to_have_value("199")
            assert await page.evaluate("__app.simulation.allocation") == before
            await view("experiments")
            chooser = dock.locator("header select")
            await chooser.select_option(ids[0][0])
            await page.wait_for_function("id => __app.simulation.state?.scenario_id === id", arg=ids[0][0])
            assert await page.evaluate("__app.simulation.state.phase") == "baseline"
            first_exp = dock.locator(".simulation-experiment")
            await first_exp.locator("summary").click()
            await first_exp.locator('[data-experiment-field="demand"]').fill("")
            await chooser.select_option("s04-hirtshals-ferries")
            await page.wait_for_function("() => __app.simulation.state?.scenario_id === 's04-hirtshals-ferries'")
            assert await page.evaluate("__app.simulation.state.phase") == "restored"
            await expect(allocation.locator('[data-network-field="source_budget"]')).to_have_value("12")
            await dock.get_by_role("button", name="Return to Explore").click()
            await expect(dock).not_to_be_visible()
            await opener.click()
            await page.wait_for_function("() => __app.simulation.state?.scenario_id === 's04-hirtshals-ferries'")
            await view("experiments")
            await expect(allocation.locator('[data-network-field="source_budget"]')).to_have_value("12")
            await chooser.select_option(ids[0][0])
            await page.wait_for_function("id => __app.simulation.state?.scenario_id === id", arg=ids[0][0])
            await expect(first_exp.locator('[data-experiment-field="demand"]')).to_have_value("")
            await chooser.select_option("s04-hirtshals-ferries")
            await page.wait_for_function("() => __app.simulation.state?.scenario_id === 's04-hirtshals-ferries'")
            await expect(allocation.locator('[data-network-field="source_budget"]')).to_have_value("12")
            await page.screenshot(path=str(out / ("allocation-mobile.png" if mobile else "allocation-desktop.png")))
            timed = dock.locator(".simulation-timed")
            await timed.locator("summary").first.click()
            await timed.locator('[data-timed-field="period_minutes"]').fill("240")
            await timed.get_by_role("button", name="Run timed experiment").click()
            assert await page.evaluate("__app.simulation.timedExperiment.intervention.rows[1].destinations.map(d=>d.arrived)") == [10,5]
            assert await page.evaluate("__app.simulation.timedExperiment.intervention.rows[1].destinations.map(d=>d.dispatched)") == [0,10]
            period = timed.locator('[data-timed-field="period"]')
            applied = await page.evaluate("__app.simulation.timedExperiment")
            await period.select_option("2")
            await expect(timed.locator("[data-timed-period-summary]")).to_contain_text("2/2 baseline → 1/2 intervention")
            await expect(timed.locator("[data-timed-recovery]")).to_contain_text("1 active restrictions")
            await period.select_option("6")
            await expect(timed.locator("[data-timed-recovery]")).to_contain_text("Scheduled restrictions have ended")
            assert await page.evaluate("__app.simulation.timedExperiment") == applied
            await timed.get_by_role("button", name="Run sensitivity grid").click()
            assert await page.evaluate("__app.simulation.timedSensitivity.cases.length") == 9
            await timed.get_by_role("button", name="Save timed experiment").click()
            await expect(timed.locator("[data-timed-status]")).to_contain_text("saved")
            await timed.locator('[data-timed-field="source_budget"]').fill("0")
            await timed.get_by_role("button", name="Load timed experiment").click()
            await expect(timed.locator('[data-timed-field="source_budget"]')).to_have_value("15")
            # The scoped schedule editor keeps draft and calculated output separate.
            saved = await page.evaluate("JSON.parse(localStorage.getItem('nordicciv.timed.v2:s04-hirtshals-ferries'))")
            assert saved["version"] == 2
            schedule = timed.get_by_text("Configure connection schedules and limits", exact=True)
            await schedule.click()
            await timed.get_by_role("button", name="Add restriction").click()
            row = timed.locator('[data-restriction-id="r2"]')
            await row.locator('[data-timed-field="restriction_mode"]').select_option("limited")
            await row.locator('[data-timed-field="restriction_end"]').fill("3")
            await row.locator('[data-timed-field="restriction_restore"]').fill("2")
            await row.locator('[data-timed-field="restriction_extra"]').fill("30")
            await row.locator('[data-timed-field="restriction_cap"]').fill("3")
            before_timed = await page.evaluate("__app.simulation.timedExperiment")
            await expect(timed).to_contain_text("Service area: unavailable")
            assert await page.evaluate("__app.simulation.timedExperiment") == before_timed
            await timed.get_by_role("button", name="Run timed experiment").click()
            assert await page.evaluate("__app.simulation.timedExperiment.intervention.rows[0].destinations[0].dispatched") == 3
            assert await page.evaluate("__app.simulation.timedExperiment.intervention.rows[1].destinations[0].dispatched") == 0
            await timed.get_by_role("button", name="Load timed experiment").click()
            await expect(row).to_have_count(0)
            # Portable v1 input maps transparently; rejected imports leave the applied model intact.
            legacy = json.loads(json.dumps(saved))
            legacy["version"] = 1
            legacy["model"] = "bounded-timed-dispatch/v1"
            legacy["config"].pop("schema_version")
            legacy["config"]["disruptions"] = [
                {"id": r["target"]["id"], **{k:r[k] for k in ("start","end","mode","extra_min","cap")}}
                for r in saved["config"]["disruptions"]
            ]
            upload = timed.locator('input[type="file"]')
            await upload.set_input_files({"name":"legacy.json","mimeType":"application/json","buffer":json.dumps(legacy).encode()})
            await expect(timed.locator("[data-timed-status]")).to_contain_text("legacy windows migrated")
            assert await page.evaluate("__app.simulation.timedExperiment") == before_timed
            await upload.set_input_files({"name":"oversized.json","mimeType":"application/json","buffer":b"x"*32769})
            await expect(timed.locator("[data-timed-status]")).to_contain_text("oversized")
            assert await page.evaluate("__app.simulation.timedExperiment") == before_timed
            await upload.set_input_files({"name":"invalid.json","mimeType":"application/json","buffer":b'{"version":2}'})
            await expect(timed.locator("[data-timed-status]")).to_contain_text("Incompatible")
            assert await page.evaluate("__app.simulation.timedExperiment") == before_timed
            await schedule.click()
            await timed.get_by_text("Published reference context and calibration limits", exact=True).click()
            await expect(timed).to_contain_text("729,000 tonnes")
            await page.screenshot(path=str(out / ("timed-mobile.png" if mobile else "timed-desktop.png")))
            await timed.locator('[data-timed-field="source_budget"]').fill("13")
            await chooser.select_option(ids[0][0])
            await page.wait_for_function("id => __app.simulation.state?.scenario_id === id", arg=ids[0][0])
            await chooser.select_option("s04-hirtshals-ferries")
            await page.wait_for_function("() => __app.simulation.state?.scenario_id === 's04-hirtshals-ferries'")
            await expect(timed.locator('[data-timed-field="source_budget"]')).to_have_value("13")
            await view("history")
            page.once("dialog", lambda dialog: dialog.accept())
            await dock.get_by_role("button", name="Discard exercise draft").click()
            await page.wait_for_function("() => __app.simulation.state?.phase === 'baseline'")
            await view("experiments")
            await allocation.locator("summary").first.click()
            await allocation.get_by_role("button", name="Load allocation").click()
            await expect(allocation.locator('[data-network-field="source_budget"]')).to_have_value("15")
            await dock.get_by_role("button", name="Return to Explore").click()
            await expect(dock).not_to_be_visible()
            assert await page.evaluate("!__app.simulation.active")
            await page.goto(url.split("#")[0]+"#simulation="+ids[0][0])
            await page.wait_for_function("() => __app.simulation?.state?.scenario_id === 's02a-bornholm-ferry-closure'")
            if not mobile:
                await page.locator("#council").click()
                assert await page.evaluate("!__app.simulation.active")
                await expect(page.get_by_role("region", name="Council")).to_be_visible()
            ok(label, True, {"scenario_load_ms":times,"scenarios":7})
        except Exception as exc:
            await page.screenshot(path=str(out / ("simulation-mobile-failure.png" if mobile else "simulation-desktop-failure.png")))
            ok(label, False, str(exc))
        finally:
            await ctx.close()
