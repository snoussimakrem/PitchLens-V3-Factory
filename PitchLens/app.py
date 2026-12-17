import io, os, re, zipfile
import logging
from threading import Lock, BoundedSemaphore
import pymupdf
from pptx import Presentation
from dotenv import load_dotenv
from fastapi import FastAPI, UploadFile, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from engine import ROOT, graph, ReviewError, clean, validate, retrieve, aggregate, scorecard
from extraction import pdf_page_text, pptx_slide_text

if not os.getenv("VERCEL"):
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")
app = FastAPI(title="PitchLens")
logger = logging.getLogger(__name__)
pdf_lock = Lock()
slot = BoundedSemaphore(2)
MAX_UPLOAD_BYTES = 4 * 1024 * 1024


def check(slides):
    if not 1 <= len(slides) <= 40 or sum(map(len, slides)) > 30000:
        raise HTTPException(422, "Use 1–40 slides and up to 30,000 characters.")
    if not any(s.strip() for s in slides):
        raise HTTPException(
            422, "No readable text. Run OCR first or paste the slide text."
        )
    return [normalize_slide(s) for s in slides]


def normalize_slide(text):
    """Normalize spaces while preserving paragraph, table, and column boundaries."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").replace("\t", "    ")
    return "\n".join(re.sub(r"[ ]{2,}", " ", line).strip() for line in text.split("\n")).strip()


def extract(name, data):
    if len(data) > MAX_UPLOAD_BYTES:
        raise HTTPException(413, "Maximum upload size is 4 MB.")
    try:
        if name.endswith(".pdf"):
            with pdf_lock, pymupdf.open(stream=data, filetype="pdf") as doc:
                if doc.needs_pass or not doc.is_pdf or len(doc) > 40:
                    raise ValueError()
                slides = [pdf_page_text(page) for page in doc]
        elif name.endswith(".pptx"):
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                if (
                    len(z.infolist()) > 2000
                    or sum(f.file_size for f in z.infolist()) > 60_000_000
                ):
                    raise ValueError()
            deck = Presentation(io.BytesIO(data))

            slides = [pptx_slide_text(s) for s in deck.slides]
        elif name.endswith(".txt"):
            slides = re.split(r"(?m)^[ \t]*---[ \t]*\r?$", data.decode("utf-8-sig"))
        else:
            raise HTTPException(415, "Choose PDF, PPTX or TXT.")
        return check(slides)
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(
            422, "Cannot read this deck. Check format, encryption and size limits."
        ) from None


@app.get("/api/status")
def status():
    provider = (
        "Groq"
        if os.getenv("GROQ_API_KEY", "").strip()
        else "OpenRouter"
        if os.getenv("OPENROUTER_API_KEY", "").strip()
        else ""
    )
    return {"configured": bool(provider), "provider": provider}


@app.post("/api/extract")
def upload(file: UploadFile):
    return dict(
        slides=extract((file.filename or "").lower(), file.file.read(MAX_UPLOAD_BYTES + 1))
    )


class Deck(BaseModel):
    slides: list[str] = Field(min_length=1, max_length=40)


@app.post("/api/review")
def review(deck: Deck):
    slides = check(deck.slides)
    if not slot.acquire(blocking=False):
        raise HTTPException(429, "Two reviews running. Retry shortly.")
    try:
        return graph.invoke({"slides": slides})
    except ReviewError as e:
        raise HTTPException(503, str(e))
    except Exception:
        logger.exception("Unexpected error while reviewing a deck")
        raise HTTPException(503, "The review could not be completed. Please retry.") from None
    finally:
        slot.release()


@app.get("/api/example/{case}")
def example(case: str):
    if case not in ("sample", "forecast"):
        raise HTTPException(404)
    stem = ROOT / "examples" / case
    slides = extract("example.txt", stem.with_suffix(".txt").read_bytes())
    report = validate(stem.with_suffix(".json").read_text(), slides)
    return dict(
        slides=slides,
        report=report,
        refs=retrieve(slides),
        model="Prepared example",
        score=aggregate(report),
        scorecard=scorecard(report),
        attempts=0,
    )


app.mount("/", StaticFiles(directory=ROOT / "static", html=True), name="ui")
