"""Cold-cache QR landing screen. 4 Mbps down, 1 Mbps up, 80 ms latency."""

import json
import os

from playwright.sync_api import sync_playwright

URL = os.getenv("URL", "http://127.0.0.1:8080")
out = []
with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.getenv("CHROMIUM"))
    for width in (320, 360, 390, 430):
        page = b.new_page(
            viewport=dict(width=width, height=820),
            is_mobile=True,
            has_touch=True,
            reduced_motion="reduce",
        )
        dev = page.context.new_cdp_session(page)
        dev.send("Network.enable")
        dev.send("Network.setCacheDisabled", {"cacheDisabled": True})
        dev.send(
            "Network.emulateNetworkConditions",
            dict(
                offline=False,
                latency=80,
                downloadThroughput=500000,
                uploadThroughput=125000,
                connectionType="cellular4g",
            ),
        )
        page.goto(URL + "/?pin=012345", wait_until="commit")
        page.get_by_label("Your name").wait_for()
        page.get_by_role("button", name="Join game").wait_for()
        ready = page.evaluate("performance.now()")
        assert page.evaluate("document.body.scrollWidth <= innerWidth")
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.tagName !== 'BODY'")
        out.append({"width": width, "ready_ms": round(ready)})
        page.context.close()
    print(json.dumps(out))
    assert all(r["ready_ms"] < 2000 for r in out)
