"""Regression coverage for layout, evidence grounding, screening and provider routing."""

import json
import httpx
import pymupdf
from pptx import Presentation
from pptx.util import Inches
import pytest

import engine
from app import ROOT, example, extract, post, upload
from extraction import pdf_page_text, pptx_slide_text, screen_slides


def v3_fixture(slides):
    data = engine._legacy(example("sample")["report"], slides)
    # Keep the prepared legacy review valid for appended synthetic test slides.
    data["slide_feedback"] = [dict(
        slide=i, role="core", summary="Test fixture slide review.",
        evidence=[dict(slide=i, quote=engine.clean(text)[:250])],
        strengths=[], improvements=[]
    ) for i, text in enumerate(slides, 1)]
    return data


def test_pdf_column_order_and_numeric_rows():
    with pymupdf.open() as doc:
        page = doc.new_page(width=800, height=600)
        page.insert_textbox((50, 50, 750, 90), "Market and traction", fontsize=18)
        page.insert_textbox((50, 140, 340, 200), "TAM $1B\nSAM $100M", fontsize=14)
        page.insert_textbox((450, 140, 740, 200), "SOM $10M\nARR $1.2M", fontsize=14)
        text = pdf_page_text(page)
    assert "[LEFT COLUMN]" in text and "[RIGHT COLUMN]" in text
    assert text.index("TAM $1B") < text.index("SAM $100M")
    assert text.index("SOM $10M") < text.index("ARR $1.2M")
    assert "Market and traction" in text


def test_pptx_table_rows_and_columns_preserved():
    deck = Presentation()
    slide = deck.slides.add_slide(deck.slide_layouts[6])
    table = slide.shapes.add_table(3, 3, Inches(1), Inches(1), Inches(7), Inches(2)).table
    for r, row in enumerate([
        ("Sites", "Price / month", "ARR"),
        ("100", "$50", "$60,000"),
        ("200", "$50", "$120,000"),
    ]):
        for c, value in enumerate(row):
            table.cell(r, c).text = value
    text = pptx_slide_text(slide)
    assert "Sites | Price / month | ARR" in text
    assert "100 | $50 | $60,000" in text
    assert "200 | $50 | $120,000" in text


@pytest.mark.parametrize("copy,reason", [
    ("Follow us on Instagram\nSubscribe for product updates", "promotional / closing slide"),
    ("Lorem ipsum dolor sit amet", "template placeholder"),
    ("", "blank / unreadable"),
])
def test_filler_screening(copy, reason):
    assert screen_slides([copy]) == {1: reason}


def test_whole_deck_citation_must_be_on_cited_slide():
    slides = example("sample")["slides"]
    data = v3_fixture(slides)
    data["fit"]["strengths"][0]["evidence"][0]["slide"] = 1
    with pytest.raises(ValueError, match="does not match cited slide"):
        engine.validate(json.dumps(data), slides)


def test_report_covers_all_sections_and_slides_with_explainable_score():
    slides = example("sample")["slides"]
    result = engine.validate(json.dumps(v3_fixture(slides)), slides)
    assert {section["section"] for section in result["story_sections"]} == set(engine.SECTIONS)
    assert {item["slide"] for item in result["slide_feedback"]} == set(range(1, len(slides) + 1))
    assert result["overall_confidence"] in {"low", "medium", "high"}
    assert engine.scorecard(result)["weights"] == engine.WEIGHTS


def test_screened_slide_cannot_be_cited_or_scored():
    slides = example("sample")["slides"] + ["Follow us on Instagram for updates"]
    data = v3_fixture(slides)
    data["slide_feedback"][-1].update(role="promotional", evidence=[])
    data["excluded_slides"] = []
    result = engine.validate(json.dumps(data), slides)
    assert result["excluded_slides"] == [{"slide": len(slides), "reason": "promotional / closing slide"}]
    data["fit"]["weaknesses"][0]["evidence"] = [dict(slide=len(slides), quote="Follow us on Instagram")]
    with pytest.raises(ValueError, match="screened-out slide"):
        engine.validate(json.dumps(data), slides)


def test_market_hierarchy_checked_only_for_comparable_evidenced_values():
    slides = example("sample")["slides"] + [
        "TAM $1B USD annual. SAM $100M USD annual. SOM $10M USD annual."
    ]
    data = v3_fixture(slides)
    data["market_sizes"] = [
        dict(category="TAM", amount="$1B", currency_or_unit="USD annual", basis="Total", evidence=[dict(slide=8, quote="TAM $1B USD annual")]),
        dict(category="SAM", amount="$100M", currency_or_unit="USD annual", basis="Serviceable", evidence=[dict(slide=8, quote="SAM $100M USD annual")]),
        dict(category="SOM", amount="$10M", currency_or_unit="USD annual", basis="Obtainable", evidence=[dict(slide=8, quote="SOM $10M USD annual")]),
    ]
    result = engine.validate(json.dumps(data), slides)
    assert any(c["title"] == "TAM / SAM / SOM nesting" and c["status"] == "consistent" for c in result["financial_checks"])
    inconsistent_slides = slides + ["Correction: SOM $2B USD annual."]
    data = v3_fixture(inconsistent_slides)
    data["market_sizes"] = [
        dict(category="TAM", amount="$1B", currency_or_unit="USD annual", basis="Total", evidence=[dict(slide=8, quote="TAM $1B USD annual")]),
        dict(category="SAM", amount="$100M", currency_or_unit="USD annual", basis="Serviceable", evidence=[dict(slide=8, quote="SAM $100M USD annual")]),
        dict(category="SOM", amount="$2B", currency_or_unit="USD annual", basis="Obtainable", evidence=[dict(slide=9, quote="SOM $2B USD annual")]),
    ]
    result = engine.validate(json.dumps(data), inconsistent_slides)
    assert any(c["title"] == "TAM / SAM / SOM nesting" and c["status"] == "inconsistent" for c in result["financial_checks"])


def test_mrr_arr_arithmetic_detects_conflict():
    slides = example("sample")["slides"] + ["MRR $10k USD; ARR $100k USD."]
    result = engine._automatic_financial_checks(slides, {"market_sizes": []})
    assert result and result[0]["status"] == "inconsistent"


def test_groq_transport_uses_configured_free_model(monkeypatch):
    slides = example("sample")["slides"]
    report = v3_fixture(slides)
    monkeypatch.setenv("GROQ_API_KEY", "fake-groq-key")
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)

    def fake(url, headers, json, timeout):
        assert url == "https://api.groq.com/openai/v1/chat/completions"
        assert json["model"] == "openai/gpt-oss-20b"
        assert json["response_format"] == {"type": "json_object"}
        assert headers["Authorization"] == "Bearer fake-groq-key"
        return httpx.Response(200, json={
            "model": "openai/gpt-oss-20b",
            "choices": [{"message": {"content": json_module_dumps}}],
        }, request=httpx.Request("POST", url))

    json_module_dumps = json.dumps(report)
    monkeypatch.setattr(engine.httpx, "post", fake)
    response = post(slides)
    assert response.status_code == 200
    assert response.json()["model"] == "openai/gpt-oss-20b"
    assert "fake-groq-key" not in response.text


def test_pdf_airbnb_regression_parser():
    fixture = ROOT / "tests" / "fixtures" / "airbnb_sample.pdf"
    if not fixture.exists():
        pytest.skip("Download fixture with tests/fetch_deck_fixtures.py")
    slides = extract(fixture.name, fixture.read_bytes())
    assert len(slides) >= 8
    assert any("problem" in s.lower() for s in slides)


def test_real_startup_deck_regression_parser():
    fixture = ROOT / "tests" / "fixtures" / "buffer_seed.pdf"
    if not fixture.exists():
        pytest.skip("Download fixture with tests/fetch_deck_fixtures.py")
    slides = extract(fixture.name, fixture.read_bytes())
    assert len(slides) >= 8
    assert any("buffer" in s.lower() for s in slides)

