"""Generate explicitly authored reference reviews and format fixtures."""

from pathlib import Path
import json
from pptx import Presentation
import pymupdf

root = Path(__file__).parent


def f(slide, quote, reason, action):
    return dict(slide=slide, quote=quote, reason=reason, action=action)


def dim(score, strength, weakness, risk):
    return dict(score=score, strength=strength, weakness=weakness, risk=risk)


for paid in (True, False):
    stem = root / ("sample" if paid else "forecast")
    slides = stem.with_suffix(".txt").read_text().split("\n---\n")
    report = dict(
        problem="Independent pharmacies report weekly stockouts despite manual checks.",
        solution="Predict shortages from sales history and draft orders for approval.",
        causal_link="Earlier orders could prevent a stockout if the supplier can deliver in time. The pilot does not quantify avoided shortages.",
        payment="reported" if paid else "forecast",
        clarity=dim(
            73,
            f(
                3,
                "drafts purchase orders for pharmacist approval",
                "The buyer can see where human oversight enters.",
                "Keep this phrase in the opening demo.",
            ),
            f(
                4,
                "Our AI optimizes everything. It save time.",
                "The universal claim is vague and the verb disagrees with its subject.",
                "Replace both sentences with “ReStock drafts replenishment orders for pharmacist review.”",
            ),
            "A buyer could incorrectly infer that orders are placed automatically.",
        ),
        story=dim(
            60 if paid else 49,
            f(
                2,
                "12 of 20 pharmacists",
                "A local interview count introduces the problem before the product.",
                "Follow the interviews with one concrete reorder example.",
            ),
            f(
                7,
                "hire two engineers",
                "The narrative jumps from a pilot to hiring. Team, distribution and market size are missing.",
                "Before the ask, show who sells to pharmacies and the milestone this hire unlocks.",
            ),
            "Hiring may increase costs before the founders have a repeatable sales channel.",
        ),
        fit=dim(
            71 if paid else 45,
            f(
                6,
                "Two paid for the next month."
                if paid
                else "Eight pharmacies tried the product",
                "Two of eight paid for one month. Renewal remains unknown."
                if paid
                else "The trial signals interest. No payment is reported.",
                "Track renewals by cohort."
                if paid
                else "Ask trial sites for a paid commitment.",
            ),
            f(
                5,
                "expand across North Africa",
                "Local interviews cannot establish regional demand or forecast accuracy.",
                "Compare stockout rates before and after deployment at matched sites.",
            ),
            "Supplier delays may dominate forecasting errors.",
        ),
        questions=[
            "Did either paying site renew after month one?"
            if paid
            else "Has any pilot pharmacy paid an invoice?",
            "How many stockouts were prevented after controlling for supplier delays?",
        ],
    )
    stem.with_suffix(".json").write_text(json.dumps(report, indent=2))
    deck = Presentation()
    pdf = pymupdf.open()
    for s in slides:
        slide = deck.slides.add_slide(deck.slide_layouts[5])
        slide.shapes.title.text = s
        page = pdf.new_page(width=960, height=540)
        page.insert_textbox((55, 160, 905, 480), s, fontsize=32)
    pdf.save(str(stem.with_suffix(".pdf")))
    deck.save(stem.with_suffix(".pptx"))
