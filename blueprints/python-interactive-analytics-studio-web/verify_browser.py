"""Exercise the generated analytics studio in a real Chromium browser.

The native source launcher must already be serving the zero-palette project.
The two generated palette variants are mounted on a second local Waitress server.
"""

import argparse
from importlib import import_module
from pathlib import Path
import re
import sys
from tempfile import TemporaryDirectory
from threading import Thread
from zipfile import ZipFile

from playwright.sync_api import Browser, expect, sync_playwright
from waitress import create_server
from werkzeug.middleware.dispatcher import DispatcherMiddleware
from werkzeug.wrappers import Response


def workspace(browser: Browser, url: str, evidence: Path) -> None:
    """Check real painted components, drill-through, export, import and layout."""
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    def record_console(message):
        if message.type == "error" and not message.location.get("url", "").endswith("/favicon.ico"):
            errors.append((message.text, message.location))
    page.on("console", record_console)
    page.goto(url)
    expect(page.locator("#record-count")).to_have_text("8,709")
    expect(page.locator("canvas").first).to_be_visible()
    assert page.locator("canvas").first.evaluate("(canvas) => canvas.toDataURL().length > 1000")
    page.screenshot(path=evidence / "overview-windows.png", animations="disabled")
    card = page.locator('[data-chart-kind="Vertical bar"]')
    card.get_by_text("Chart data", exact=True).click()
    card.get_by_role("link", name="North", exact=True).click()
    expect(page.locator(".scope .selection")).to_contain_text("North")
    expect(page.locator("#record-count")).not_to_have_text("8,709")
    page.get_by_role("link", name="Records", exact=True).click()
    page.get_by_role("row").nth(1).get_by_role("link").click()
    expect(page.get_by_role("heading", name="Daily observation")).to_be_visible()
    page.get_by_role("link", name="Back to results").click()
    expect(page.locator(".scope .selection")).to_contain_text("North")
    page.get_by_text("Export CSV", exact=True).click()
    with page.expect_download() as downloaded:
        page.get_by_role("link", name="Filtered records + context").click()
    with ZipFile(downloaded.value.path()) as archive:
        assert {"records.csv", "context.json"} == set(archive.namelist())
    page.get_by_role("link", name="Clear selection").click()
    expect(page.locator("#record-count")).to_have_text("8,709")

    page.get_by_role("link", name="Trends", exact=True).click()
    canvas = page.locator('[data-chart-kind="Line chart"] canvas')
    bounds = canvas.bounding_box()
    left, top = bounds["x"], bounds["y"]
    page.mouse.move(left + bounds["width"] * 0.24, top + 55)
    page.mouse.down()
    page.mouse.move(left + bounds["width"] * 0.60, top + 70, steps=5)
    page.mouse.up()
    expect(page.locator(".scope .selection")).to_contain_text("2025-")
    expect(page.locator("#record-count")).not_to_have_text("8,709")
    page.get_by_role("link", name="Clear selection").click()
    series = page.locator('[data-chart-kind="Multi-series line"]').get_by_role("button", name="North")
    series.click()
    expect(series).to_have_attribute("aria-pressed", "false")
    expect(page.locator("#record-count")).to_have_text("8,709")

    page.get_by_role("link", name="Distributions", exact=True).click()
    canvas = page.locator('[data-chart-kind="Scatter"] canvas')
    bounds = canvas.bounding_box()
    left, top = bounds["x"], bounds["y"]
    page.mouse.move(left + bounds["width"] * 0.63, top + 30)
    page.mouse.down()
    page.mouse.move(left + bounds["width"] * 0.86, top + bounds["height"] * 0.77, steps=5)
    page.mouse.up()
    expect(page.locator(".scope .selection")).to_contain_text("Scatter range")
    page.get_by_role("link", name="Clear selection").click()

    page.get_by_role("link", name="Component gallery", exact=True).click()
    selector = page.locator('select[name="component"]')
    expect(selector.locator("option")).to_have_count(24)
    choices = selector.locator("option").all_text_contents()
    assert len(choices) == 24
    for choice in choices:
        selector.select_option(label=choice)
        with page.expect_navigation():
            page.get_by_role("button", name="Show component").click()
        expect(selector).to_have_value(choice)
        if choice not in {"KPI card", "Data table", "Summary / pivot table"}:
            canvas = page.locator("canvas")
            assert canvas.evaluate(
                "(c) => c.getContext('2d').getImageData(0, 0, c.width, c.height).data.some(n => n !== 0)"
            ), choice

    page.get_by_role("link", name="Settings", exact=True).click()
    expect(page.locator("[data-palette-picker]")).to_have_count(0)
    with page.expect_download() as sample:
        page.get_by_role("link", name="Download sample CSV").click()
    page.get_by_label("Daily observations").set_input_files(sample.value.path())
    page.get_by_role("button", name="Preview import").click()
    expect(page.get_by_role("heading", name=re.compile("ready to import"))).to_be_visible()
    page.get_by_role("button", name="Confirm import").click()
    expect(page.get_by_role("status")).to_contain_text("Imported")
    expect(page.get_by_role("table", name="Import history")).to_contain_text("Imported")
    page.get_by_role("link", name="Settings", exact=True).click()
    page.locator(".dataset-actions summary").filter(has_text="Undo latest import").click()
    undo = page.locator(".dataset-actions details[open]")
    undo.get_by_label("Confirm this change").check()
    page.get_by_role("button", name="Undo latest import").click()
    expect(page.get_by_role("status")).to_contain_text("Reversed")

    for width, height in ((1024, 768), (390, 844)):
        page.set_viewport_size({"width": width, "height": height})
        page.get_by_role("link", name="Overview", exact=True).click()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"), width
        expect(page.get_by_role("button", name="Apply filters")).to_be_visible()
    page.screenshot(path=evidence / "overview-390-windows.png", animations="disabled", full_page=True)
    assert not errors, errors
    context.close()


def palette_app(source: Path, data: Path):
    """Load the generated app from its published project only."""
    sys.path.insert(0, str(source / "src"))
    try:
        config = import_module("studio_web.config")
        web = import_module("studio_web.web")
        return web.create_app(config.Settings.load(data_dir=data), log_to_disk=False)
    finally:
        sys.path.pop(0)
        for name in tuple(sys.modules):
            if name == "studio_web" or name.startswith("studio_web."):
                sys.modules.pop(name)


def palettes(browser: Browser, projects: Path, data: Path, evidence: Path) -> None:
    """Verify selected palettes and browser preference isolation on sibling mounts."""
    single = palette_app(projects / "analytics-web-single", data / "single")
    multi = palette_app(projects / "analytics-web-multi", data / "multi")
    fallback = palette_app(projects / "analytics-web-multi", data / "fallback")
    app = DispatcherMiddleware(Response(status=404), {"/single": single, "/multi": multi, "/sibling": fallback})
    server = create_server(app, host="127.0.0.1", port=0)
    thread = Thread(target=server.run, daemon=True)
    thread.start()
    context = browser.new_context(viewport={"width": 1440, "height": 900})
    page = context.new_page()
    origin = f"http://127.0.0.1:{server.effective_port}"
    root = page.locator("html")
    try:
        page.goto(origin + "/single/workspace/settings")
        expect(root).to_have_attribute("data-palette", "forest-mint-dark")
        expect(page.locator("body")).to_have_css("background-color", "rgb(16, 26, 24)")
        expect(page.locator("[data-palette-picker]")).to_have_count(0)
        page.goto(origin + "/multi/workspace/settings")
        expect(root).to_have_attribute("data-palette", "warm-coral-light")
        expect(page.locator("body")).to_have_css("background-color", "rgb(247, 235, 228)")
        picker = page.get_by_label("Color palette")
        picker.select_option("forest-mint-dark")
        page.get_by_label("Display scale").select_option("115")
        page.reload()
        expect(picker).to_have_value("forest-mint-dark")
        expect(root).to_have_attribute("data-scale", "115")
        page.get_by_role("link", name="Overview", exact=True).click()
        expect(page.locator(".kpi").first).to_have_css("background-color", "rgb(25, 37, 33)")
        swatches = root.evaluate("""(html) => {
            const style = getComputedStyle(html);
            return Array.from({length: 5}, (_, i) => style.getPropertyValue('--chart-' + (i + 1)).trim());
        }""")
        assert len(set(swatches)) == 5 and all(swatches), swatches
        page.screenshot(path=evidence / "overview-dark-windows.png", animations="disabled")
        page.goto(origin + "/sibling/workspace/settings")
        expect(root).to_have_attribute("data-palette", "warm-coral-light")
        expect(root).to_have_attribute("data-scale", "100")
        page.goto(origin + "/multi/workspace/settings")
        expect(root).to_have_attribute("data-palette", "forest-mint-dark")
        page.evaluate("""() => {
            const key = Object.keys(localStorage).find(key => key.includes('"/multi/"') && !key.endsWith(':scale'));
            localStorage.setItem(key, 'unavailable');
        }""")
        page.reload()
        expect(root).to_have_attribute("data-palette", "warm-coral-light")
        expect(root).to_have_attribute("data-scale", "115")
    finally:
        context.close()
        server.close()
        server.task_dispatcher.shutdown()
        thread.join(timeout=5)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", type=Path, required=True)
    parser.add_argument("--url", required=True)
    parser.add_argument("--projects", type=Path, required=True)
    parser.add_argument("--evidence", type=Path, required=True)
    args = parser.parse_args()
    args.evidence.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright, TemporaryDirectory(prefix="analytics-web-palettes-") as data:
        browser = playwright.chromium.launch(executable_path=args.browser, headless=True)
        try:
            workspace(browser, args.url, args.evidence)
            palettes(browser, args.projects, Path(data), args.evidence)
            print(f"Browser workflows passed on Chromium {browser.version}.")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
