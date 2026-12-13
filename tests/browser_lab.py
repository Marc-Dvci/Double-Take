"""Exercise the local workbench, or point the same flow at a live QNX bridge."""

import json
import sys
import threading

from playwright.sync_api import sync_playwright

from doubletake.server import make_server


def drive(page, url, axe):
    page.set_default_timeout(30000)
    page.goto(url)
    page.locator(".lablink").click()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.add_script_tag(path=axe)

    def audit():
        failures = page.evaluate(
            "async()=> (await axe.run()).violations.map(v=>[v.id,v.nodes.map(n=>n.target)])"
        )
        assert not failures, failures
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")

    def run():
        page.click("#run")
        page.wait_for_function(
            "document.querySelector('#progress').textContent.startsWith('Completed')"
        )

    run()
    assert "Duplicate #481" in page.inner_text("#note")
    page.screenshot(path="out/workbench.png")
    audit()
    page.click("#back")
    page.click("#forward")
    page.locator("#index").press("Home")
    page.locator("#ledger button").last.click()
    page.click("#details summary")
    assert "worker" in page.inner_text("#detailsText") or "restart" in page.inner_text(
        "#detailsText"
    )
    with page.expect_download() as save:
        page.click("#savePlan")
    with page.expect_download() as evidence:
        page.click("#dump")
    assert json.loads(evidence.value.path().read_text())["plan"] == json.loads(
        save.value.path().read_text()
    )
    page.select_option("#preset", index=1)
    run()
    assert "Conflict accepted" in page.inner_text("#note")
    page.select_option("#preset", index=2)
    page.click("#append")
    page.locator("#items .entry").last.locator("input").first.fill("1234")
    page.locator("#items .entry").last.locator("input").last.fill("66")
    page.locator("#items .entry").last.locator("select").select_option("after")
    run()
    assert "Unconfirmed #1234" in page.inner_text("#note")
    page.locator("#items button").last.click()
    page.select_option("#preset", index=3)
    run()
    assert page.inner_text("#note").count("confirmed once") == 2
    page.click("#shuffle")
    assert page.locator("#items .entry").count() >= 1
    page.select_option("#device", "print")
    page.select_option("#left", "keyed")
    assert page.is_disabled("#run")
    page.select_option("#right", "blind")
    with page.expect_file_chooser() as picker:
        page.click("#load")
    picker.value.set_files(save.value.path())
    page.wait_for_function("document.querySelector('#device').value==='duck'")
    page.set_viewport_size({"width": 390, "height": 844})
    run()
    audit()
    page.click('a[href="/matrix"]')
    page.wait_for_selector("#grids table")
    page.add_script_tag(path=axe)
    audit()
    assert page.locator("td a.fail").count() == 8
    page.select_option("#pick", "print")
    page.locator("td a.fail").first.click()
    page.wait_for_function("document.querySelector('#device').value==='print'")
    run()
    assert "Duplicate" in page.inner_text("#note")
    assert not errors


def main(axe, channel=None, url=None):
    if not url:
        srv = make_server(0)
        t = threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(channel=channel)
            page = b.new_page(viewport={"width": 1440, "height": 1030})
            drive(page, url or f"http://127.0.0.1:{srv.server_port}/", axe)
            b.close()
    finally:
        if not url:
            srv.shutdown()
            t.join()
            srv.server_close()
    print("Workbench browser checks passed")


if __name__ == "__main__":
    main(*sys.argv[1:])
