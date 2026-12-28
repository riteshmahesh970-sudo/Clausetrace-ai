"""Optional end-to-end test. Install Playwright and Chromium in your test environment."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError
from urllib.request import urlopen

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def app(temp):
    cmd = [os.environ.get("APP_PYTHON", sys.executable), "-u", "ClauseTrace.py", "--no-browser",
           "--db", str(temp / "smoke.sqlite3"), "--port", "18676"]
    proc = subprocess.Popen(cmd, cwd=ROOT, stdout=subprocess.PIPE, text=True)
    try:
        url = proc.stdout.readline().strip().split()[-1]
        assert url.startswith("http://127.0.0.1:")
        for _ in range(100):
            try:
                with urlopen(url, timeout=1):
                    break
            except URLError:
                time.sleep(0.1)
        else:
            raise RuntimeError("Local server did not start")
        yield url
    finally:
        proc.terminate()
        proc.wait(timeout=15)
        proc.stdout.close()


def fit(page):
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 1")


def check_portable(page):
    page.goto((ROOT / "docs" / "index.html").as_uri())
    assert page.locator("[data-panel]:visible h2").inner_text() == "Minimum CGPA"
    assert page.locator("[data-panel]:visible strong").all_text_contents() == ["7.5", "7.0", "7.5"]
    page.get_by_text("Deadline", exact=True).click()
    page.locator("[data-panel]:visible summary").first.click()
    assert "12 February" in page.locator("details[open] mark").inner_text()
    fit(page)
    page.locator("#try").click()
    page.locator("#example").click()
    assert page.locator(".result").count() == 2
    page.locator("#changes").uncheck()
    assert page.locator(".result").count() == 3
    page.locator("#erase").click()
    assert not page.locator("#a").input_value() and page.locator("#findings").is_hidden()
    page.locator("#file-a").set_input_files(
        {"name": "a.txt", "mimeType": "text/plain", "buffer": b"Fee: 25\nNote: <em>A</em>"})
    page.wait_for_function("document.querySelector('#a').value.startsWith('Fee:')")
    page.locator("#b").fill("Fee: 35\nNote: B")
    page.locator("#compare").click()
    assert page.locator(".result").count() == 2
    assert "<em>A</em>" in page.locator("#results").inner_text()
    assert page.locator("#results em").count() == 0
    fit(page)
    page.locator("#erase").click()
    assert page.locator("#results").text_content() == ""


def check_app(page, url):
    page.goto(url)
    page.locator("[data-fields=attention]").click()
    assert page.locator("[data-field]").count() == 3
    page.locator("[data-field='1']").click()
    assert "different values" in page.locator(".whyfield").inner_text()
    page.locator("[data-resolution]").click()
    page.locator("input[value='late-1']").check()
    page.locator("#reason").fill("Confirm with placement office.")
    page.locator("#saveChoice").click()
    page.wait_for_selector("#modal", state="hidden")
    assert page.locator("[data-field]").count() == 2
    page.locator("[data-fields=reviewed]").click()
    assert "Confirm with placement office." in page.locator(".decision").inner_text()
    fit(page)
    for kind in ["summary", "json", "html"]:
        page.locator("[data-out]").click()
        with page.expect_download() as event:
            page.locator("[data-exportkind=" + kind + "]").click()
        data = event.value.path().read_text(encoding="utf-8")
        if kind == "summary":
            assert json.loads(data)["reviewed"] == 1 and "placement office" not in data
        else:
            assert "Confirm with placement office." in data
    page.reload()
    page.locator("[data-fields=reviewed]").click()
    assert page.locator("[data-field]").count() == 1
    page.set_viewport_size({"width": 360, "height": 780})
    fit(page)


def main():
    with tempfile.TemporaryDirectory() as temp, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get("CT_CHROMIUM"))
        page = browser.new_page()
        page.set_default_timeout(8000)
        errors, outbound = [], []
        page.on("pageerror", lambda error: errors.append(str(error)))

        def offline(route):
            if route.request.url.startswith(("file://", "http://127.0.0.1:")):
                route.continue_()
            else:
                outbound.append(route.request.url)
                route.abort()

        page.route("**/*", offline)
        for width in (320, 390, 1280):
            page.set_viewport_size({"width": width, "height": 850})
            check_portable(page)
        with app(Path(temp)) as url:
            check_app(page, url)
        browser.close()
        assert not errors, errors
        assert not outbound, outbound
        print("PASS portable sample, TXT input, differences, clearing and widths 320/390/1280")
        print("PASS local review queue, persistence, downloads, width 360 and no external requests")


if __name__ == "__main__":
    main()
