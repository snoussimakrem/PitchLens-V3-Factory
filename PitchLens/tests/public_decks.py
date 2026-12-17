"""Optional network check of public PDF extraction. Does not send data to a model."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import httpx
from app import app
from fastapi.testclient import TestClient
from engine import AIR

client = TestClient(app)
for url in [AIR, "https://biznesfunding.com/static/pdf-pitch/Airbnb.pdf"]:
    response = httpx.get(url, timeout=45, follow_redirects=True)
    response.raise_for_status()
    out = client.post("/api/extract", files={"file": ("airbnb.pdf", response.content)})
    slides = out.json()["slides"]
    assert len(slides) >= 8 and all(slides)
    assert "local" in slides[0].lower() and "problem" in slides[1].lower()
    print(url, len(slides), sum(map(len, slides)))
