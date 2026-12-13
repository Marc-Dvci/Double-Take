"""Drive the standalone report in Chromium. Pass a local axe-core script."""

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright


def run(axe, channel=None):
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=channel)
        page = browser.new_page(
            viewport={"width": 1440, "height": 920}, reduced_motion="reduce"
        )
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(4000)
        page.goto(Path("out/index.html").resolve().as_uri())
        page.add_script_tag(path=axe)

        def audit():
            results = page.evaluate(
                "async()=> (await axe.run()).violations.map(v=>[v.id,v.nodes.map(n=>n.target)])"
            )
            if results:
                print(results)
            return len(results)

        def snap(name):
            page.screenshot(path="out/" + name + ".png")

        def text(el):
            return page.inner_text("#" + el)

        def click(el):
            page.click("#" + el)

        def choose(el, v):
            page.select_option("#" + el, v)

        snap("console")
        assert text("headline") == "One order. Two ducks."
        violations = audit()
        click("compare")
        assert text("state0") == text("state1") == "ESRCH"
        assert text("count0") == "0 / 1" and text("count1") == "1 / 1"
        snap("compare")
        page.locator("#seek").press("End")
        click("play")
        page.wait_for_function("document.querySelector('#seek').value==='1'")
        click("play")
        click("next")
        assert text("count1") == "1 / 1"
        click("prev")
        page.locator("#seek").press("End")
        assert text("count1") == "2 / 1"
        click("raw")
        assert "restart" in text("trace")
        violations += audit()
        click("close")
        with page.expect_download() as download:
            click("save")
        assert len(json.loads(download.value.path().read_text())["runs"]) == 150
        choose("policy", "keyed")
        assert text("count1") == "1 / 1"
        snap("keyed")
        choose("fixture", "print")
        assert text("headline") == "One order. One job."
        choose("policy", "stop")
        assert text("score0").lower() == "missing"
        choose("fixture", "duck")
        choose("policy", "blind")
        choose("lane1", "7")
        click("shorten")
        assert text("count1") == "2 / 1"
        choose("lane0", "1")
        page.locator("#events0 button").first.click()
        assert text("state0") == "Queued"
        page.locator("summary").click()
        page.locator(".pick").nth(3).click()
        page.set_viewport_size({"width": 390, "height": 844})
        snap("mobile")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        violations += audit()
        assert not errors, errors
        assert not violations, violations
        print("Browser", browser.version, "passed")
        browser.close()


if __name__ == "__main__":
    run(*sys.argv[1:])
