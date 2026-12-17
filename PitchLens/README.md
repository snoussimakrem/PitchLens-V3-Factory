# PitchLens

An investor screening workspace for early-stage decks. Open a PDF, PPTX or UTF-8 text file, inspect the extracted slides, then request an evidence-linked report. Compare the two prepared examples without a key. AI analysis of new decks needs your own Groq or OpenRouter key. Groq is preferred when both are configured. The app uses direct free-tier APIs and has no paid fallback.

## Ubuntu quick start

Use Python 3.12 with venv installed. The React app is prebuilt. Run from the extracted PitchLens directory.

    bash start.sh

Visit http://127.0.0.1:8000. The first run installs Python dependencies and creates a blank .env. Try both examples and open the slide 6 citations. To enable inference, stop the server with Ctrl+C, put one provider key in .env and rerun bash start.sh. Groq is selected when both keys are set; get a key at https://console.groq.com/keys. OpenRouter is used otherwise; get a key at https://openrouter.ai/keys. Do not put either key in a frontend file or share your .env.

    GROQ_API_KEY=your_groq_key_here
    OPENROUTER_API_KEY=your_openrouter_key_here

For Windows PowerShell use the following commands, editing .env before starting the server.

    py -3.12 -m venv .venv
    .\.venv\Scripts\python -m pip install -r requirements-dev.txt
    if (!(Test-Path .env)) { Copy-Item .env.example .env }
    notepad .env
    .\.venv\Scripts\python -m uvicorn app:app --host 127.0.0.1 --port 8000

Alternatively run docker compose up --build. Recreate the container after editing .env. Docker is optional.

## First real review

1. Upload examples/sample.pdf. Check that slide 6 reports two payments. The upload goes to your local server. AI analysis requires pressing Analyze.
2. Inspect the three findings pairs and open their citations. Download JSON or print to PDF.
3. Repeat with examples/forecast.pptx. Here all eight payments are predictions. A model describing achieved revenue is wrong, even if it gives a plausible score.
4. Try a new deck. Fix any omitted chart data in the editor. Keep --- on its own line between slides. Uploads are limited to 4 MB, 40 slides and 30,000 characters. Image-only decks require external OCR. Speaker notes, visuals and layout are not evaluated.

The examples are authored references, never substituted for model output. With no key you can extract files and view examples. Groq uses `openai/gpt-oss-20b`; OpenRouter uses `openrouter/free`. Free model supply, JSON support and quota vary. If rate limited, wait. Invalid evidence gets one regeneration, then a visible failure. See [Groq's rate limits](https://console.groq.com/docs/rate-limits) and [OpenRouter's free router](https://openrouter.ai/docs/guides/routing/routers/free-router).

## Deploy to Vercel Hobby

The project is configured for Vercel's native Python runtime. In Vercel, import the repository and set **Root Directory** to `PitchLens`. Keep the build command from `vercel.json` (`cd web && npm ci && npm run build`); it compiles the React app into `static/` before the Python runtime packages FastAPI. FastAPI serves the UI and existing `/api/...` routes, so the frontend keeps its relative API URLs. The generated static files can be served from Vercel's CDN.

In **Project Settings → Environment Variables**, add `GROQ_API_KEY` for Production (and any Preview/Development scopes you use). Add `OPENROUTER_API_KEY` only if you want the existing fallback provider. These are server-side variables; never add a key to `web/`, `static/`, or a `VITE_`/`NEXT_PUBLIC_` variable. Redeploy after changing environment variables. Groq is chosen when both keys are configured.

Uploads are capped at 4 MiB to stay below Vercel Functions' 4.5 MB request-body limit. The FastAPI function has a 60-second maximum duration, and each provider request has a 24-second timeout. A review can make a second provider request if the first response fails validation. Qdrant remains in-memory and is recreated as needed; no deck or review data is persisted between function invocations. Keep Vercel's Python 3.12 runtime selected (declared in `.python-version`).

For a local production-build check, run `cd web && npm ci && npm run build`, then from `PitchLens` run `.venv/bin/python -m compileall -q .`. To deploy later, connect the repository in Vercel or use the Vercel CLI after setting the project root and server-side environment variables. Nothing in this repository deploys or pushes automatically.

## Architecture and decisions

React → FastAPI extraction → editable slide list → LangGraph calibration, review and synthesis → Pydantic validation and local score → report.

* PyMuPDF and python-pptx preserve slide positions including blanks. PDF processing is serialized.
* Embedded Qdrant ranks six editorial calibration notes with local binary vocabulary vectors and cosine similarity. The best note from each source enters the prompt. This small lexical index needs no external embedding service. Overlap is imperfect, especially outside English. Inspect the notes and source links in every report.
* Buffer informs the traction check, LinkedIn informs the separation of adoption and monetization, and the Airbnb reproduction illustrates the connection between pain and product. These are qualitative anchors, not trained weights or a representative investor dataset. Source URLs are in engine.py.
* One model request covers the three analyst roles together to conserve free quota. Groq is preferred when configured; otherwise requests go to OpenRouter. The model considers ambiguous phrasing, spelling, overload and repetition, narrative links across ten common sections, and the causal link between pain and product. It proposes risks, revisions and questions. The server requires two quotes per dimension and checks exact case-sensitive text on the specified slide after whitespace normalization. It cannot prove that an interpretation is correct.
* The weighted score uses 25% clarity, 30% story and 45% fit because evidence of a real customer problem matters most here. These weights are design choices. Each score uses the bands in engine.SYSTEM. The total is neither a funding probability nor an investment recommendation.
* Run locally only. There is no authentication or persistent deck database. A review transmits extracted text to the configured provider. Use authorized, nonconfidential data. Exports include slide text. Keep tracing disabled. Never publish keys, confidential decks or private reports. Before multi-user deployment add authentication, stricter ingress limits, isolated parsing and retention controls.

## Real model evaluation

After setting the key, run the following from the host project folder.

    .venv/bin/python benchmark.py
    .venv/bin/python benchmark.py --full

The first command sends two fictional decks. The second sends seven. Each can use up to two free calls per case, so start with the pair. Optional --repeat 2 requests independent repeats for comparison. Outputs go under runs/ with model name, input, report, payment match and manual review guide. Compare scores within a model when possible. The router may select different models. Exit status checks provider success, validation and payment labels. Directional checks are diagnostic and human review is essential. See TESTING.md.

## Development

    .venv/bin/python -m pip install -r requirements-dev.txt pytest playwright
    .venv/bin/python -m pytest -q
    .venv/bin/python -m playwright install chromium
    .venv/bin/python tests/simulated.py
    .venv/bin/python tests/browser.py
    .venv/bin/python tests/public_decks.py

Only browser.py requires the server running at port 8000. public_decks.py downloads public PDFs for parser checks only. No test above requests AI. Rebuild the frontend with Node and npm using cd web, npm ci, then npm run build. API schema at http://127.0.0.1:8000/docs. The GitHub Actions workflow runs offline model tests and browser checks on pushes and pull requests.
