# Link graph, investigative copilot, dataset ingest

Built on the idea from the owner's earlier Trinetra project (graphs over fused evidence, a dual-path copilot, an annotated 3D tree), redesigned for this system's data and safety rules. Not copied from it.

## What it does

1. **Ingest** evidence one item at a time, or a whole CSV/JSON dataset (`/ingest-dataset`, up to 200 rows, 2 MB). Every row becomes an analysis job; the rows are grouped into one case. The models run first and the normal analysis reports appear.
2. **Link graph** (`/graph`): NetworkX graph of analyses and the indicators they contain (links, emails, phone numbers, UPI handles, QR payment handles, file hashes) plus cases and, for administrators, consented citizen reports. Two analyses are related when they share an indicator.
3. **Copilot** (floating chat on every signed-in page): plain-English, Hindi or Gujarati questions about your own analyses.
4. **Tree**: the graph neighbourhood around the thing a question was about, with a role and a note on each node and a short narrative. Drawn in 2D (SVG) or 3D (Three.js, falls back to 2D if WebGL is unavailable).
5. **Case summary report** (PDF) for any case, including bulk-ingested ones.
6. **Public help bot** on `/check` and `/awareness`: answers common questions from a fixed FAQ by TF-IDF similarity. No AI model, nothing stored.

## Safety design

- **The copilot never writes SQL.** A question is matched to one of a fixed set of parameterised queries (summary, recent/high-risk, scam types, analyst decisions, linked groups, reused indicators, citizen reports) or to a direct lookup of one named thing (job id, `SK-` reference, link, email, phone, UPI handle, file hash). Question text is never concatenated into SQL (there is a test for it).
- **Scoping.** A user's graph and answers cover only their own analyses and cases. Administrators may widen to everyone's and to citizen reports. Citizen-report questions answer "administrators only" for others.
- **Citations and honesty.** Answers list the records they came from and what was not found. Nothing is ever called safe; "no warning signs found" always carries "not proof of safety".
- **Campaigns are proposals.** Connected groups of analyses that share an indicator are shown as "proposed", with the reason, and need an analyst to confirm. A shared indicator shows reuse, not who is behind it.
- **Optional AI layer (off by default).** `COPILOT_LLM_ENABLED=true` plus at least one key enables it. The model may only (a) rephrase an answer already computed from the database and (b) annotate graph nodes. It never sees raw phone numbers or email addresses (masked), receives evidence as fenced untrusted data, and its output is discarded unless it is valid JSON, short, makes no safety claim, and contains **no number that was not in the facts it was given**. On any failure the deterministic answer is used, so everything works with no key.
- **Providers.** Gemini (Google Generative Language API) and Groq (OpenAI-compatible), tried in the order of `COPILOT_LLM_PROVIDERS`, across all configured keys and models. A rate-limited key cools down (60 s or `Retry-After`), a rejected key is skipped for an hour, server errors and timeouts cool a model for 20 s. Keys come only from environment variables and are never logged; usage counts (not keys) are visible to administrators.

## Adding your keys (do this after the stack is up)

Edit the **private** `.env` in the repository root (it is git-ignored). Use either provider or both:

```
COPILOT_LLM_ENABLED=true
COPILOT_LLM_PROVIDERS=gemini,groq
GEMINI_API_KEY_1=<your Gemini key>
GROQ_API_KEY_1=<your Groq key>
```

Then `docker compose up -d` (no rebuild needed). Open the copilot: the header says "AI rephrasing on" and answers show an "AI-phrased" tag when the model's reply passed validation. Optional model overrides: `GEMINI_MODELS`, `GROQ_MODELS` (comma-separated).

**Verification status.** The AI layer is covered by tests that mock the HTTP calls (success, rate-limit rotation, rejected key, malformed JSON, timeout, invented numbers, safety claims, masked contact details). On 2026-11-01 it was also run **live against Groq** with four keys: the copilot answered "Give me a summary" and "Are any analyses linked?" through the real API in `llm` mode (the reply passed the grounding check), at about 0.8 s per call. Gemini has not been run live (no Gemini key).

**Groq model choice (checked 2026-11-01).** Groq's deprecation page lists `llama-3.3-70b-versatile` and `llama-3.1-8b-instant` for shutdown and the live `/models` endpoint no longer returns them. The default is now `openai/gpt-oss-120b`, with `openai/gpt-oss-20b` as the backup. Both are on Groq's *production* list (previews can be withdrawn at short notice), and Groq names them as the replacement for its retired models. Groq gives no fixed notice period (past notices ranged from 8 days to about 3 months), so re-check the deprecation page before each release; override with `GROQ_MODELS` without a code change.

## Endpoints (all under `/api/v1`, signed-in unless noted)

| Method and path | Purpose |
|---|---|
| `GET /graph/overview?scope=mine\|all` | summary, reused indicators, proposed groups, drawable slice (`all` is admin-only) |
| `GET /graph/ego?entity=&depth=` | neighbourhood of a node (depth 1 to 3, capped at 150 nodes / 400 edges) |
| `POST /graph/tree` | ego graph plus roles, notes and narrative (rule-based, or AI-annotated when enabled) |
| `POST /copilot/query` | `{question, language}` returns answer, citations, records, tree entity, mode |
| `GET /copilot/status`, `DELETE /copilot/memory` | LLM status (no keys), clear this user's short chat memory |
| `POST /ingest/bulk` | multipart CSV/JSON, creates a case and one job per row |
| `GET /cases/{id}/report.pdf` | case summary PDF |
| `POST /public/help`, `GET /public/help/suggestions` | public FAQ bot (no sign-in) |

## Limits

- Graph building reads at most the 2000 most recent analyses and 2000 citizen reports in scope and is cached until the data changes.
- Memory is the last six turns per user, in the server process (lost on restart).
- Matching is exact on extracted values; there is no fuzzy or semantic similarity, so a link with a different tracking parameter is a different node.
- Hindi and Gujarati answer templates and the FAQ are drafts needing native-speaker review; Gujarati detection itself is unvalidated.
- The 3D view needs WebGL and is meant for demonstration; the 2D view carries the same information.
