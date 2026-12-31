"""End-to-end test of the distributed single-file player in Chromium."""

import argparse
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

PAGE = Path(__file__).resolve().parents[1] / "docs" / "index.html"


def smoke(preview=False):
    errors, requests = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True, executable_path=os.environ.get("CHROMIUM")
        )
        page = browser.new_page(viewport={"width": 1280, "height": 960})
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("request", lambda r: requests.append(r.url))
        page.goto(PAGE.as_uri())
        element = page.locator
        expect(element("#caseTitle")).to_have_text("One tick early")
        if preview:
            element("#faults .trace").screenshot(path=PAGE.with_name("recovery.png"))
        for case in range(11):
            element("#scenario").select_option(str(case))
            expect(element("#first")).to_be_enabled()
            assert page.evaluate(
                "rows.length === trial.length && index === rows.findIndex(r => r.different)"
            )
            element("#repair").click()
            expect(element("#first")).to_be_disabled()
            element("#repair").click()
            expect(element("#first")).to_be_enabled()
        element("#scenario").select_option("0")
        element("#extend").click()
        expect(element("#tickLabel")).to_have_text("Tick 10")
        assert page.evaluate("!rows[10].different && rows[10].left[0]==='ACTIVE'")
        element("#first").click()
        expect(element("#tickLabel")).to_have_text("Tick 9")
        element("#missing").check()
        element("#windowSize").fill("65")
        element("#seq").fill("4294967295")
        element("#age").select_option("1")
        element("#edit button.primary").click()
        assert page.evaluate(
            "size===65 && frames[9].seq===4294967295 && frames[9].stamp===12 && frames[9].missing"
        )
        element("#reset").click()
        element("#prev").click()
        expect(element("#tickLabel")).to_have_text("Tick 8")
        element("#play").click()
        expect(element("#tickLabel")).to_have_text("Tick 9")
        element("nav a[href='#recording']").click()
        for tick, phase in [
            (4, "Active"),
            (170, "Degraded"),
            (192, "Degraded"),
            (196, "Active"),
        ]:
            element(f"[data-jump='{tick}']").click()
            expect(element("#reading")).to_contain_text(phase)
        element("#zoom").click()
        expect(element("#sample")).to_have_attribute("max", "599")
        element("nav a[href='#proof']").click()
        expect(element("#proof")).to_be_visible()
        for selector in ("#n", "#streak"):
            element(selector).press("End")
            expect(element(selector)).to_have_value("100")
        expect(element(".bitstring")).to_have_text("1" * 100)
        page.set_viewport_size({"width": 360, "height": 790})
        for route in ("faults", "recording", "proof"):
            element(f"nav a[href='#{route}']").click()
            expect(element("#" + route)).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        assert not errors, errors
        assert all(r.startswith("file:") for r in requests), requests
        browser.close()
        print(
            "11 trace selections, repair, edit, extension, navigation and proof controls passed offline."
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--preview", action="store_true", help="also save the README figure"
    )
    smoke(parser.parse_args().preview)
