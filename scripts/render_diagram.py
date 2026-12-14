"""Render docs/architecture.mmd to the committed docs/architecture.png.

    python scripts/render_diagram.py

Needs Playwright with Chromium (pip install -r requirements-dev.txt, then playwright install chromium)
and network access to load Mermaid.
"""

from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
MERMAID = "https://cdn.jsdelivr.net/npm/mermaid@11.4.1/dist/mermaid.min.js"
THEME = {
    "background": "#ffffff",
    "primaryColor": "#ffffff",
    "primaryBorderColor": "#57606a",
    "primaryTextColor": "#1f2328",
    "lineColor": "#57606a",
    "noteBkgColor": "#fff4c2",
    "noteBorderColor": "#c9a227",
    "fontFamily": "Segoe UI, Helvetica, Arial, sans-serif",
    "fontSize": "16px",
}
HALO = ".messageText { paint-order: stroke fill; stroke: #ffffff; stroke-width: 10px; stroke-linejoin: round; }"
INIT = (
    "theme => { mermaid.initialize({ startOnLoad: false, theme: 'base', themeVariables: theme, themeCSS: '"
    + HALO
    + "', "
    "sequence: { useMaxWidth: false, mirrorActors: false, actorMargin: 28, width: 120, noteMargin: 10, messageMargin: 30 } }); "
    "return mermaid.run(); }"
)


def main():
    src = ROOT / "docs/architecture.mmd"
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(
            device_scale_factor=2, viewport={"width": 1000, "height": 1400}
        )
        page.set_content(
            '<body style="margin:0;background:#fff"><div id="d" style="display:inline-block;padding:20px">'
            '<pre class="mermaid"></pre></div></body>'
        )
        page.eval_on_selector(
            "pre.mermaid",
            "(e, c) => { e.textContent = c; }",
            src.read_text(encoding="utf-8"),
        )
        page.add_script_tag(url=MERMAID)
        page.evaluate(INIT, THEME)
        page.wait_for_selector("pre.mermaid svg")
        # Draw the lifelines first, so the white halo keeps each label readable where a line crosses it.
        page.evaluate(
            "() => { const svg = document.querySelector('pre.mermaid svg');"
            " for (const l of [...svg.querySelectorAll('line.actor-line')].reverse())"
            " svg.insertBefore(l.closest('g') || l, svg.firstChild); }"
        )
        page.locator("#d").screenshot(path=str(src.with_suffix(".png")))
        width = page.locator("#d").bounding_box()["width"]
        browser.close()
    print(f"docs/architecture.png, {width:.0f} px wide at 1x")


if __name__ == "__main__":
    main()
