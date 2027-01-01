import os

from playwright.sync_api import sync_playwright

url = os.getenv("URL", "http://127.0.0.1:8080")


def click(page, name):
    page.get_by_role("button", name=name, exact=True).first.click()


with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=os.getenv("CHROMIUM"), args=["--no-sandbox"]
    )
    p = browser.new_page()
    p.set_default_timeout(5000)
    errors = []
    p.on("pageerror", lambda e: errors.append(str(e)))
    p.goto(url + "/studio")
    p.get_by_label("Username").fill("admin")
    p.get_by_label("Password").fill(os.environ["ADMIN_PASSWORD"])
    click(p, "Sign in →")
    click(p, "New quiz")
    p.wait_for_timeout(100)
    p.get_by_placeholder("Quiz title").fill("Code Storm")
    p.get_by_placeholder("Type a question").fill(
        "Which type stores a single character in C?"
    )
    for i, v in enumerate(["char", "double", "float", "void"]):
        p.get_by_placeholder(f"Option {i + 1}").fill(v)
    click(p, "Correct 1")
    p.get_by_text("Saved ✓").wait_for()
    click(p, "Add question")
    p.get_by_placeholder("Type a question").fill("Temporary")
    # Use a real multi-step drag from the grip through the drop target.
    p.get_by_text("Question 2", exact=True).wait_for()
    cards = p.locator("aside button[draggable=true]")
    grip = cards.nth(1).locator("svg").bounding_box()
    target = cards.first.bounding_box()
    x = grip["x"] + grip["width"] / 2
    y = target["y"] + target["height"] / 2
    p.mouse.move(x, grip["y"] + grip["height"] / 2)
    p.mouse.down()
    p.mouse.move(x, y, steps=14)
    p.mouse.move(x + 6, y, steps=3)
    p.mouse.up()
    p.get_by_text("Question 1", exact=True).wait_for()
    assert p.get_by_placeholder("Type a question").input_value() == "Temporary"
    click(p, "Delete question")
    p.get_by_text("Saved ✓").wait_for()
    click(p, "Preview")
    p.get_by_text("char", exact=False).last.wait_for()
    click(p, "Exit preview")
    click(p, "Done")
    p.get_by_text("Code Storm", exact=True).first.wait_for()
    assert not errors, errors
    print("Browser editor passed", flush=True)
    click(p, "Start Hosting")
    p.locator("#qr").wait_for()
    p.get_by_label("Enable audio").click()
    for _ in range(70):
        if p.locator("audio").evaluate("a=>a.currentTime>0"):
            break
        p.wait_for_timeout(100)
    else:
        raise AssertionError(
            p.locator("audio").evaluate("a=>[a.paused,a.error?.message]")
        )
    p.get_by_label("Mute audio").click()
    p.locator("#qr").wait_for()
    link = p.locator("a[target=_blank]").get_attribute("href")
    import io

    import zxingcpp
    from PIL import Image

    assert (
        zxingcpp.read_barcode(
            Image.open(io.BytesIO(p.locator("#qr").screenshot()))
        ).text
        == link
    )
    phone = browser.new_page(
        viewport={"width": 390, "height": 844}, is_mobile=True, has_touch=True
    )
    phone.set_default_timeout(6000)
    phone.on("pageerror", lambda e: errors.append(str(e)))
    phone.goto(url)
    phone.get_by_label("Game PIN").wait_for()
    phone.screenshot(path="data/entry.png")
    phone.goto(link)
    phone.get_by_label("Your name").fill("Freshman")
    click(phone, "Bot 13")
    phone.screenshot(path="data/pick.png")
    assert phone.evaluate("document.body.scrollWidth <= innerWidth")
    click(phone, "Join game")
    phone.get_by_text("You're in, Freshman!").wait_for()
    p.get_by_text("1 / 200 players").wait_for()
    click(p, "Lock lobby")
    p.get_by_text("Unlock lobby").wait_for()
    p.reload()
    p.get_by_text("Unlock lobby").wait_for()
    phone.reload()
    phone.get_by_text("You're in, Freshman!").wait_for()
    p.wait_for_timeout(450)
    p.screenshot(path="data/lobby.png")
    assert not errors, errors
    print("Lobby and refresh passed", flush=True)
    click(p, "Start")
    phone.get_by_text("GET READY").wait_for()
    phone.locator(".pads").wait_for(timeout=9000)
    assert phone.locator(".pads button").count() == 4
    assert "char" not in phone.locator("body").inner_text()
    phone.screenshot(path="data/pads.png")
    phone.locator(".pads button").first.tap()
    phone.get_by_text("Correct!", exact=True).wait_for()
    p.get_by_text("Leaderboard →").wait_for()
    assert not errors, errors
    print("Countdown / question / result passed", flush=True)
    click(p, "Leaderboard →")
    click(p, "Show podium →")
    p.get_by_text("On the podium").wait_for()
    p.wait_for_timeout(1300)
    p.screenshot(path="data/podium.png")
    p.get_by_text("View report →").click()
    p.get_by_text("100 marks", exact=True).wait_for()
    p.locator("summary").first.click()
    p.get_by_text("Correct · A", exact=False).wait_for()
    with p.expect_download() as download:
        p.get_by_text("Export CSV").click()
    assert "Freshman" in download.value.path().read_text()
    assert not errors, errors
    print("Leaderboard, podium, report and CSV passed")
