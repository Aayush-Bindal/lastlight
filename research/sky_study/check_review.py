"""Optional local smoke test with Playwright and installed Chrome. No responses retained."""

import json
from pathlib import Path

from playwright.sync_api import expect, sync_playwright

from .review import DEST, parse


def check():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(channel="chrome", headless=True)
        try:
            seen = set()
            for n in range(1, 6):
                ctx = browser.new_context(
                    viewport={"width": 375 if n % 2 else 1024, "height": 812},
                    offline=True,
                )
                page = ctx.new_page()
                errors = []
                page.on("pageerror", lambda err: errors.append(str(err)))
                page.goto((DEST / f"pack-{n}.html").as_uri())
                ids = page.evaluate("trials.map(r=>r.id)")
                assert not seen.intersection(ids)
                seen.update(ids)
                assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")

                def ready():
                    page.wait_for_function(
                        "document.getElementById('photo').naturalWidth>0 && document.getElementById('photo').complete"
                    )

                ready()
                page.keyboard.press("ArrowLeft")
                page.locator("#undo").click()
                for i in range(len(ids)):
                    ready()
                    if i == 0:
                        page.locator("#frames button").last.click()
                        box = page.locator("#photo").bounding_box()
                        page.mouse.move(box["x"] + 20, box["y"] + 40)
                        page.mouse.down()
                        page.mouse.move(box["x"] + 120, box["y"] + 40)
                        page.mouse.up()
                    elif i == 1:
                        page.keyboard.press("ArrowDown")
                    else:
                        page.locator("[data-vote=skip]").click()
                expect(page.locator("#save")).to_be_disabled()
                page.check("#consent")
                with page.expect_download() as info:
                    page.click("#save")
                payload = json.loads(Path(info.value.path()).read_bytes())
                _, answers, _ = parse(payload, [ids])
                assert answers[0]["vote"] == "pretty" and answers[0]["peak"] == 15
                assert answers[1]["vote"] == "ordinary" and answers[2]["vote"] == "skip"
                assert not errors, errors
                ctx.close()
            assert len(seen) == 62
            print("Passed five offline packs, 57 evenings plus five repeats.")
        finally:
            browser.close()


if __name__ == "__main__":
    check()
