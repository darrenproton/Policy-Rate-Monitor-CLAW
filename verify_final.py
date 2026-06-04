"""Final headless browser verification of the BIS Policy Rate Monitor."""
import asyncio
from playwright.async_api import async_playwright

URL = "http://localhost:8347"
OUT = "/home/darren/.openclaw/workspace/bis-policy-rate-monitor/screenshots"

async def main():
    import os
    os.makedirs(OUT, exist_ok=True)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        page = await browser.new_page(viewport={"width": 1400, "height": 900})

        # 1. Load page
        print("1. Loading page...")
        await page.goto(URL, wait_until="networkidle")
        await page.wait_for_timeout(3000)
        await page.screenshot(path=f"{OUT}/final_01_full_page.png", full_page=True)
        print("   Screenshot: final_01_full_page.png")

        # 2. Chart only
        canvas = page.locator("#chart")
        await canvas.scroll_into_view_if_needed()
        await page.wait_for_timeout(500)
        await canvas.screenshot(path=f"{OUT}/final_02_chart.png")
        print("   Screenshot: final_02_chart.png")

        # Get chart position
        box = await canvas.bounding_box()
        cs = await page.evaluate("() => ({ml: chartState.ml, mt: chartState.mt, pw: chartState.pw, ph: chartState.ph})")

        # 3. Drag to zoom into ~2019-2022
        print("2. Testing drag-to-zoom (selecting ~2019-2022)...")
        sx = box['x'] + cs['ml'] + cs['pw'] * 0.35
        sy = box['y'] + cs['mt'] + cs['ph'] * 0.5
        ex = box['x'] + cs['ml'] + cs['pw'] * 0.65

        await page.mouse.move(sx, sy)
        await page.mouse.down()
        for i in range(1, 21):
            await page.mouse.move(sx + (ex - sx) * i / 20, sy)
            await page.wait_for_timeout(30)
        await page.wait_for_timeout(300)
        await page.screenshot(path=f"{OUT}/final_03_drag_selection.png", full_page=True)
        print("   Screenshot: final_03_drag_selection.png (selection box visible)")

        await page.mouse.up()
        await page.wait_for_timeout(3000)
        await canvas.screenshot(path=f"{OUT}/final_04_zoomed_chart.png")
        print("   Screenshot: final_04_zoomed_chart.png")

        start_val = await page.locator("#startDate").input_value()
        end_val = await page.locator("#endDate").input_value()
        print(f"   Date range after drag: {start_val} → {end_val}")

        # 4. Zoom in further
        print("3. Testing Zoom In button...")
        await page.locator("text=Zoom In").click()
        await page.wait_for_timeout(2500)
        await canvas.scroll_into_view_if_needed()
        await canvas.screenshot(path=f"{OUT}/final_05_zoom_in.png")
        start_val = await page.locator("#startDate").input_value()
        end_val = await page.locator("#endDate").input_value()
        print(f"   Date range after zoom in: {start_val} → {end_val}")

        # 5. Zoom out
        print("4. Testing Zoom Out button...")
        await page.locator("text=Zoom Out").click()
        await page.wait_for_timeout(2500)
        await canvas.scroll_into_view_if_needed()
        await canvas.screenshot(path=f"{OUT}/final_06_zoom_out.png")
        start_val = await page.locator("#startDate").input_value()
        end_val = await page.locator("#endDate").input_value()
        print(f"   Date range after zoom out: {start_val} → {end_val}")

        # 6. Reset
        print("5. Testing Reset button...")
        await page.locator("text=Reset").click()
        await page.wait_for_timeout(2500)
        await canvas.scroll_into_view_if_needed()
        await canvas.screenshot(path=f"{OUT}/final_07_reset.png")
        start_val = await page.locator("#startDate").input_value()
        end_val = await page.locator("#endDate").input_value()
        print(f"   Date range after reset: {start_val} → {end_val}")

        # 7. Hover tooltip
        print("6. Testing hover tooltip...")
        box = await canvas.bounding_box()
        await page.mouse.move(box['x'] + cs['ml'] + cs['pw'] * 0.55, box['y'] + cs['mt'] + cs['ph'] * 0.4)
        await page.wait_for_timeout(800)
        tooltip_visible = await page.evaluate("() => document.getElementById('tooltip').style.display !== 'none'")
        await page.screenshot(path=f"{OUT}/final_08_tooltip.png", full_page=True)
        print(f"   Tooltip visible: {tooltip_visible}")
        tooltip_html = await page.evaluate("() => document.getElementById('tooltip').innerHTML")
        print(f"   Tooltip content: {tooltip_html[:200]}")

        # 8. Summary table
        rows = await page.locator("#summaryBody tr").count()
        print(f"7. Summary table: {rows} country rows")

        # 9. Check for errors
        err = await page.evaluate("() => document.getElementById('error-msg').style.display")
        print(f"8. Error display: {err}")

        await browser.close()
        print("\n✅ All verifications complete!")

asyncio.run(main())
