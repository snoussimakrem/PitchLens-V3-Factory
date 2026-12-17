"""Isolated browser integration check. Never contacts OpenRouter."""

import json, os, sys, threading, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import uvicorn
from playwright.sync_api import sync_playwright
import engine
from app import app, example


def simulated(messages):
    assert "Two paid" in messages[1]["content"]
    return json.dumps(example("sample")["report"]), "SIMULATED"


if __name__ == "__main__":
    engine.infer = simulated
    os.environ["OPENROUTER_API_KEY"] = "test-only"
    server = uvicorn.Server(
        uvicorn.Config(app, host="127.0.0.1", port=0, log_level="error")
    )
    th = threading.Thread(target=server.run, daemon=True)
    th.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.05)
    port = server.servers[0].sockets[0].getsockname()[1]
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.getenv("CHROME_BIN"))
        page = b.new_page()
        page.goto(f"http://127.0.0.1:{port}")
        page.locator("input").set_input_files("examples/sample.pdf")
        page.get_by_text("Analyze with free AI").click(timeout=5000)
        page.get_by_text("AI REVIEW · SIMULATED").wait_for(timeout=5000)
        assert "Reported by founder" in page.locator("#report").inner_text()
        assert page.pdf(format="A4").startswith(b"%PDF")
        print("Simulated upload to printable report passed")
        b.close()
    server.should_exit = True
    th.join(5)
