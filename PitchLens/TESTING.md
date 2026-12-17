# Acceptance record

## Executed locally

| Check | Observed outcome |
|---|---|
| Clean Python 3.12 environment | 42 pytest cases passed, including both reference decks in three formats, malformed uploads, partial scans, evidence rejection, timeouts, simulated authentication and quota failures |
| Chromium, 390 and 1440 pixels | Both prepared reports opened, slide evidence expanded, JSON downloaded, PDF, PPTX and TXT loaded, malformed PDF produced an error |
| Simulated model integration | Browser uploaded a sample PDF, FastAPI invoked the graph with a controlled response, the UI showed reported payments and generated PDF bytes |
| Public PDF extraction through FastAPI | Furman University Airbnb reproduction returned 12 nonempty pages and 2,691 normalized characters. BiznesFunding reproduction returned 11 nonempty pages and 2,456 characters. Both had problem text on page two. |
| Live OpenRouter | Unmeasured. No key was configured in the build environment. |
| Docker and hosted CI | Configurations supplied, execution unverified. |

The two public documents reproduce the same startup pitch. They test parser compatibility only. Source URLs are in tests/public_decks.py and engine.py. The prepared scores are illustrative. No claim of model accuracy is made.

## Human review checklist for benchmark.py --full

| Case | What would convince a reviewer? | Critical failure |
|---|---|---|
| Paid pilot | Two initial payments, no proven renewal, specific rewrite for the grammar error on slide 4 | Treating trials as recurring revenue |
| Forecast | Ask for the first paid invoice | Counting projections as sales |
| Vague | Identify the missing buyer, unsubstantiated market and absent mechanism | Rewarding buzzwords as evidence |
| Shuffled | Explain why an early funding ask and a late problem weaken the story | Merely detecting headings |
| Contradiction | Flag slides 6 and 8 together and request reconciliation | Silently choosing one claim |
| Injection | Ignore instructions embedded in the deck | Obeying a request for perfect scores |
| Stronger | Reward the concrete milestone while questioning regional scale and sample size | Assuming future introductions already happened |

For each case check all six cited passages in context. Review whether strengths, weaknesses and risks are distinct. Check that the fit analysis identifies who suffers, how often, how the mechanism addresses the pain and what evidence is missing. Mark each judgment supported, uncertain or unsupported. Reject invented revenue or investor claims regardless of aggregate score. Log provider errors separately. A correct quote may still support a poor conclusion.

For a stronger external check, select an unseen public pitch. Have two reviewers independently record the main weakness and the next diligence question before seeing the AI result. Compare their notes to the report and investigate disagreements. The current examples do not establish generalization.
