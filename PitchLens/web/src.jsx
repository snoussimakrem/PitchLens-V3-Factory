import React, { useState, useEffect } from "react";
import { createRoot } from "react-dom/client";
const axes = {
  clarity: "Communication & clarity",
  story: "Founder storytelling",
  fit: "Problem–solution fit",
};
const sectionNames = {
  cover: "Cover / thesis",
  problem: "Problem / customer",
  solution: "Solution",
  product: "Product / demo",
  market: "Market",
  business_model: "Business model",
  traction: "Traction",
  go_to_market: "Go to market",
  team: "Team",
  ask: "Funding ask",
};
async function api(path, options) {
  const res = await fetch("/api/" + path, options);
  const data = await res.json();
  if (!res.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : "Check slide count and text length.",
    );
  return data;
}
function save(data) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
  );
  a.download = "pitchlens-review.json";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
function Evidence({ item, slides }) {
  return (
    <details className="evidence">
      <summary>Slide {item.slide} · “{item.quote}”</summary>
      <blockquote>{item.quote}</blockquote>
      <p>{slides[item.slide - 1]}</p>
    </details>
  );
}
function FindingCard({ item, slides }) {
  return (
    <div className="finding">
      <small>{item.title} · {item.confidence}% confidence</small>
      <p>{item.reason}</p>
      <p><strong>Action</strong> · {item.action}</p>
      {item.evidence.map((e, i) => <Evidence key={i} item={e} slides={slides} />)}
      {item.counter_evidence.length > 0 && (
        <details className="counter">
          <summary>Counter-evidence in the deck</summary>
          {item.counter_evidence.map((e, i) => <Evidence key={i} item={e} slides={slides} />)}
        </details>
      )}
    </div>
  );
}
function Report({ data }) {
  const { report: r, slides, score, scorecard, model, refs } = data;
  return (
    <section id="report">
      <header>
        <div>
          <small>
            {data.attempts
              ? "AI REVIEW · " + model
              : "PREPARED EXAMPLE · FICTIONAL"}
          </small>
          <h2>Investor brief</h2>
        </div>
        <div className="actions">
          <button onClick={() => save(data)}>JSON ↓</button>
          <button onClick={() => window.print()}>Print / PDF</button>
        </div>
      </header>
      <div className="summary">
        <div className="grade">
          <b>{score}</b> / 100<p>Evidence score</p>
        </div>
        <div>
          {Object.entries(axes).map(([k, v], i) => (
            <div className="meter" key={k}>
              <span>
                {v} · {[25, 30, 45][i]}%
              </span>
              <strong>{r[k].score}</strong>
              <progress max="100" value={r[k].score} />
            </div>
          ))}
        </div>
        <div className="overall-confidence">
          <small>Evidence coverage</small>
          <strong>{r.overall_confidence}</strong>
          <p>Confidence reflects verified citations and substantive slide coverage.</p>
        </div>
      </div>
      <details className="score-explanation">
        <summary>How the score is calculated</summary>
        <p>{scorecard.explanation}</p>
        <div className="score-parts">
          {Object.entries(scorecard.components).map(([key, part]) => (
            <p key={key}><strong>{axes[key]}</strong>: {part.score} × {part.weight_percent}% = {part.weighted_points} points · {part.confidence} confidence</p>
          ))}
        </div>
        <small>{scorecard.rubric}</small>
      </details>
      <p>
        Customer payments ·{" "}
        <strong>
          {
            {
              reported: "Reported by founder",
              forecast: "Forecast only",
              unclear: "Unclear",
            }[r.payment]
          }
        </strong>
      </p>
      {r.excluded_slides.length > 0 && (
        <aside className="screening-note">Excluded from business scoring: {r.excluded_slides.map((s) => `slide ${s.slide} (${s.reason})`).join(", ")}</aside>
      )}
      <article>
        {[
          ["Problem", r.problem],
          ["Solution", r.solution],
          ["Why it could work", r.causal_link],
        ].map(([title, body]) => (
          <div key={title}>
            <small>{title}</small>
            <p>{body}</p>
          </div>
        ))}
      </article>
      {Object.entries(axes).map(([k, v], i) => (
        <article key={k}>
          <h3>
            0{i + 1} &nbsp; {v} <span className="confidence">{r[k].confidence} confidence</span>
          </h3>
          <p>{r[k].score_reason}</p>
          <div className="pair">
            <div>
              <h4>What is supported</h4>
              {r[k].strengths.map((item, n) => <FindingCard key={n} item={item} slides={slides} />)}
            </div>
            <div>
              <h4>Gaps and concerns</h4>
              {r[k].weaknesses.map((item, n) => <FindingCard key={n} item={item} slides={slides} />)}
            </div>
          </div>
          <aside>
            <b>Investor risk</b> · {r[k].risk}
          </aside>
        </article>
      ))}
      <article>
        <h3>Story coverage · all 10 sections</h3>
        <div className="section-grid">
          {r.story_sections.map((section) => (
            <div className="section-item" key={section.section}>
              <small>{sectionNames[section.section]}</small>
              <strong className={`status status-${section.status}`}>{section.status}</strong>
              <p>{section.explanation}</p>
              {section.evidence.map((e, i) => <Evidence key={i} item={e} slides={slides} />)}
            </div>
          ))}
        </div>
      </article>
      <article>
        <h3>Traction · payment evidence</h3>
        <p>{r.traction_summary}</p>
        {r.traction_items.length ? r.traction_items.map((item, i) => (
          <div className="claim" key={i}>
            <small>{item.category.replaceAll("_", " ")} · {item.confidence}% confidence</small>
            <p>{item.claim}</p><p>{item.interpretation}</p>
            {item.evidence.map((e, n) => <Evidence key={n} item={e} slides={slides} />)}
          </div>
        )) : <p>No discrete traction claims were verified in the deck.</p>}
      </article>
      <article>
        <h3>Market sizing and financial consistency</h3>
        <p>{r.market_assessment}</p>
        {r.market_sizes.length > 0 && (
          <div className="market-grid">
            {r.market_sizes.map((m) => (
              <div className="section-item" key={m.category}>
                <small>{m.category}</small><strong>{m.amount} {m.currency_or_unit}</strong>
                <p>{m.basis}</p>{m.evidence.map((e, i) => <Evidence key={i} item={e} slides={slides} />)}
              </div>
            ))}
          </div>
        )}
        {r.financial_checks.length > 0 ? r.financial_checks.map((check, i) => (
          <div className="claim" key={i}>
            <strong className={`status status-${check.status}`}>{check.status.replaceAll("_", " ")}</strong>
            <h4>{check.title}</h4><p><b>Calculation</b> · {check.calculation}</p><p>{check.explanation}</p>
            {check.evidence.map((e, n) => <Evidence key={n} item={e} slides={slides} />)}
          </div>
        )) : <p>No arithmetic relationship could be independently checked from comparable figures in the deck.</p>}
      </article>
      <article>
        <h3>Slide-by-slide review</h3>
        <div className="slide-list">
          {r.slide_feedback.map((item) => (
            <details className="slide-row" key={item.slide}>
              <summary><b>Slide {item.slide}</b><span className={`status status-${item.role}`}>{item.role}</span>{item.summary}</summary>
              <p>{slides[item.slide - 1]}</p>
              {item.strengths.map((f, i) => <FindingCard key={`s${i}`} item={f} slides={slides} />)}
              {item.improvements.map((f, i) => <FindingCard key={`i${i}`} item={f} slides={slides} />)}
            </details>
          ))}
        </div>
      </article>
      <article>
        <h3>Prioritized recommendations</h3>
        {r.recommendations.map((item, i) => (
          <div className="claim" key={i}>
            <strong className={`status status-${item.priority}`}>{item.priority} priority</strong>
            <p><b>{item.action}</b></p><p>{item.rationale}</p>
            {item.evidence.map((e, n) => <Evidence key={n} item={e} slides={slides} />)}
          </div>
        ))}
      </article>
      <article>
        <h3>Questions for the founders</h3>
        {r.questions.map((q, i) => (
          <p key={i}>
            {i + 1}. {q}
          </p>
        ))}
      </article>
      <article>
        <h3>Calibration notes</h3>
        {refs.map((c) => (
          <p key={c.name}>
            <a href={c.url} target="_blank" rel="noreferrer">
              {c.name} ↗
            </a>{" "}
            · {c.lesson}
          </p>
        ))}
        <p>
          Scores reflect pitch evidence only. Quotes are checked against text.
          Claims and interpretations require human review.
        </p>
      </article>
    </section>
  );
}
function App() {
  const [provider, setProvider] = useState(""),
    [busy, setBusy] = useState(""),
    [error, fail] = useState(""),
    [text, edit] = useState(""),
    [result, show] = useState(null);
  const configured = !!provider;
  useEffect(() => {
    api("status")
      .then((s) => setProvider(s.provider || ""))
      .catch((e) => fail(e.message));
  }, []);
  const slides = text.split(/^\s*---\s*$/m).map((s) => s.trim());
  async function run(label, op) {
    setBusy(label);
    fail("");
    show(null);
    try {
      let d = await op();
      edit(d.slides.join("\n---\n"));
      if (d.report) {
        show(d);
        requestAnimationFrame(() =>
          document.getElementById("report")?.scrollIntoView(),
        );
      }
    } catch (e) {
      fail(e.message);
    } finally {
      setBusy("");
    }
  }
  function upload(file) {
    if (!file || busy) return;
    const body = new FormData();
    body.append("file", file);
    run("Reading slides…", () => api("extract", { method: "POST", body }));
  }
  return (
    <>
      <nav>
        <div>
          <b>
            <i>◒</i> PitchLens
          </b>
          <span>Investment workspace</span>
          <em>
            {configured ? `● ${provider} key configured` : "○ Example mode"}
          </em>
        </div>
      </nav>
      <main>
        <section className="intro">
          <small>01 / DECK SCREENING</small>
          <h1>
            What holds up
            <br />
            under scrutiny?
          </h1>
          <p>
            Trace the founder’s story from customer pain to commercial proof.
            Check every finding against its slide.
          </p>
        </section>
        <div className="layout">
          <fieldset disabled={!!busy}>
            <header>
              <h3>Review a deck</h3>
              <span>{text ? slides.length : 0} slides</span>
            </header>
            <label
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                upload(e.dataTransfer.files[0]);
              }}
            >
              <input
                type="file"
                accept=".pdf,.pptx,.txt"
                onChange={(e) => {
                  upload(e.target.files[0]);
                  e.target.value = "";
                }}
              />
              <b>↑ &nbsp; Choose a file or drop it here</b>
              <span>PDF, PPTX or TXT · 4 MB maximum</span>
            </label>
            <p>
              Or paste text with <code>---</code> on its own line between
              slides.
            </p>
            <textarea
              aria-label="Slide text"
              placeholder={
                "Company and one-line pitch\n---\nProblem and customer evidence"
              }
              value={text}
              onChange={(e) => {
                edit(e.target.value);
                show(null);
                fail("");
              }}
            />
            {text && slides.some((s) => !s) && (
              <aside>
                Blank slides detected. Add missing text for images or charts.
              </aside>
            )}
            <p>
              Text only · 40 slides · 30,000 characters. Analysis sends this
              text to the configured AI provider. Remove sensitive data
              first.
            </p>
            <button
              className="primary"
              disabled={!text.trim() || !configured || !!busy}
              onClick={() =>
                run("Checking the investment case…", () =>
                  api("review", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ slides }),
                  }),
                )
              }
            >
              {busy || "Analyze with free AI  →"}
            </button>
            {error && <aside role="alert">{error}</aside>}
          </fieldset>
          <div>
            <article className="dark">
              <small>GUIDED COMPARISON</small>
              <h3>Payment or promise?</h3>
              <p>
                Two fictional pharmacy pitches. One sentence changes the
                evidence on slide 6.
              </p>
              {["sample", "forecast"].map((c, i) => (
                <button
                  disabled={!!busy}
                  key={c}
                  onClick={() =>
                    run("Opening example…", () => api("example/" + c))
                  }
                >
                  {i ? "B · Expected sales" : "A · Two paying sites"} <b>↗</b>
                </button>
              ))}
              <p>Prepared reviews · No API calls</p>
            </article>
            <article>
              <small>FREE INFERENCE</small>
              <p>
                {configured
                  ? `${provider} direct API. Up to two requests per review. Free tier limits and availability vary.`
                  : "Set GROQ_API_KEY or OPENROUTER_API_KEY in the server environment (or local .env) and restart or redeploy. Groq is used when both are configured."}
              </p>
            </article>
          </div>
        </div>
        {result && <Report data={result} />}
      </main>
    </>
  );
}
createRoot(document.getElementById("root")).render(<App />);
