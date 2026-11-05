# Intelligence, dossiers, reports and demo mode (web)

The staff web app turns the stored analyses into something an investigator can read at a glance and hand on. Everything below is computed from the same database rows the rest of the service uses; nothing here calls a model of its own.

## Pages

| Page | What it shows |
|---|---|
| Command Centre (`/dashboard`) | Headline figures, 30-day stacked trend (IST days), weekday-by-hour heat map of medium and high items, scam types, sources, analyst decisions, reused indicators, proposed campaign cards |
| Intelligence (`/insights`) | Tabs: Trends, Campaigns, Timeline (one bar per proposed campaign from first to last item), Reused indicators, Look up (copilot lookup of one link, number, handle or hash), Citizen reports (administrators) |
| Incident Explorer (`/history`) | Search, source and "not reviewed" filters; a click opens the dossier popup (Why, Signals, Indicators, Related) |
| Incident page (`/history/{id}`) | "How this rating was reached": where the item sits in a typical scam (hook, pressure, ask), what points toward fraud, what is uncertain, where the checks disagree, what was not checked; incident PDF and evidence manifest |
| Link graph (`/graph`) | Kind filters with counts, reused-only and medium-plus-high-only switches, one layout per connected group, a node report with the neighbourhood tallies and an "Explain this" copilot briefing |
| Copilot | Knows which incident or node you opened it from (context chip); the briefing keeps stored facts, inferences and missing items apart |

## Endpoints (under `/api/v1`, signed in)

| Method and path | Purpose |
|---|---|
| `GET /insight/overview?scope=mine\|all` | The figures behind the Command Centre and Intelligence pages (`all` is administrators only) |
| `GET /insight/report.pdf?scope=` | Intelligence report (PDF): same numbers as the screen, stacked chart, campaigns, hubs, limitations |
| `GET /jobs/{id}/manifest` | JSON manifest: SHA-256 of the submitted request, of the stored result, of the original file (when one exists), and of each analyst note |
| `GET /jobs/{id}/report.pdf` | Incident report (PDF): rating, signals, indicators, decisions, limitations and the manifest |
| `POST /copilot/query` | Now also accepts `context` (max 300 characters) naming the incident or node the question is about |

## The evidence manifest

The canonical form is JSON, UTF-8, keys sorted, separators `,` and `:`, no ASCII escaping. Anyone with the stored object can recompute the hash and compare. A match shows the record is unchanged since it was hashed. It does not show the content is true, and the request text itself is never put in the manifest, only its hash.

## Demo mode

`DEMO_MODE=true` with `POSTGRES_DB=sfic_demo` runs the stack on an invented data set (`backend/tools/demo_seed.py`: 162 analyses over 30 days, five proposed campaigns, citizen reports, analyst decisions, demo logins `demo.admin`, `demo.officer1`, `demo.officer2`). Every page shows a permanent amber banner when `/health/live` reports `demo_mode`, and the intelligence PDF says the data was invented. Use it for screenshots and the video; do not quote its numbers as results.

In the demo set the message classifier labels 41 of 46 "General Spam" items as high risk. That is a property of how the demo items were generated, not a measured accuracy.

## Limits

- Scam types are labels from a classifier and can be wrong. Hindi and Gujarati wording is unreviewed; the copilot briefing is English only.
- Campaigns are proposals from shared indicators. Reuse is not identity.
- The explain panel reads stored signals; it does not re-run any check. "Not checked" lists what the stored result shows was skipped.
- The copilot's optional language-model layer only rephrases facts already computed, and its output is discarded unless every number and link appears in those facts.
