"""Run from project root with a local server, using Chrome/Chromium."""

import os
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    b = p.chromium.launch(executable_path=os.getenv("CHROME_BIN"))
    for w in [390, 1440]:
        page = b.new_page(viewport={"width": w, "height": 960})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(os.getenv("BASE_URL", "http://127.0.0.1:8000"))
        page.get_by_text("Payment or promise?").wait_for()
        for button, answer in [
            ("Two paying sites", "Reported by founder"),
            ("Expected sales", "Forecast only"),
        ]:
            page.get_by_text(button).click()
            page.get_by_text(answer).wait_for(timeout=5000)
            assert page.locator("blockquote").count() == 6
            page.locator("summary").first.click()
            assert page.locator("details p").first.is_visible()
            with page.expect_download() as dl:
                page.get_by_text("JSON ↓").click()
            assert dl.value.suggested_filename.endswith(".json")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        for file in [
            "examples/sample.pdf",
            "examples/forecast.pptx",
            "examples/sample.txt",
        ]:
            page.locator("input").set_input_files(file)
            page.wait_for_function(
                "document.querySelector('textarea').value.includes("
                + repr("expect all" if "forecast" in file else "Two paid")
                + ")",
                timeout=5000,
            )
        page.locator("input").set_input_files(
            dict(name="oops.pdf", mimeType="application/pdf", buffer=b"not pdf")
        )
        page.get_by_role("alert").wait_for(timeout=5000)
        assert not errors, errors
        print(w, "passed")
        page.close()
    b.close()
