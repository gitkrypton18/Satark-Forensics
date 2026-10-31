# Phase 05: verification, demonstration, and continuing work

Status: partly done (2026-10-31). Automated suites and a manual checklist ([tests/SMOKE_TESTS.md](../../tests/SMOKE_TESTS.md)) exist; production acceptance is not claimed. This phase does not imply all long-term product goals can be validated over one weekend.

## Verification checklist

- [x] Genuine end-to-end intake, extraction, prediction, explanations, persistence and visible reload for each supported modality (text, screenshot, PDF, EML, audio), run in the Docker stack. Entity links do not exist yet.
- [ ] Test legitimate lookalikes, rare categories, out-of-scope inputs, invalid uploads, missing feeds/models, extractor errors, retries, duplicate submissions and restarts.
- [ ] Confirm final-test provenance and absence of cross-source/template/domain leakage. Report independent versus synthetic test results separately.
- [x] Model bundle reload, checksums, pinned source hashes and label/threshold consistency are verified when the registry loads, on Windows and in the Linux container.
- [x] For the implemented scope: per-user authorization, safe evidence serving (typed, nosniff, sandboxed, access-controlled), and an audit log. Data-term review of the training sources remains in the ML documents.
- [ ] Demonstrate fictional cases with expected related and unrelated evidence; do not label similarity as confirmed coordinated crime.
- [ ] Update PROJECT_CONTEXT.md, DELIVERY_PLAN.md and relevant phase docs with actual results, run IDs, model paths, metrics, tests, blockers and next actions. No Git operations without explicit authorization.

## Continuing evaluation and data gaps

Follow [DATA_COLLECTION.md](../DATA_COLLECTION.md): initial targets are 300-500 reviewed Gujarati/mixed-language messages (longer-term 500-1,000), 200-300 benign lookalikes, 100-200 screenshots with text references, 50-100 consented recordings with transcripts, and 20-30 fictional correlation cases. These are prospective starting targets, not guaranteed statistical sufficiency or existing collections.

Generate targeted synthetic training additions only for measured gaps; retain generator/reviewer/parent/template/origin labels and partition before creating variations. Independent natural evaluation is still required for real-world claims. Human review does not make generated/scripted data natural.

## Explicit backlog rather than implied completion

- Access-gated IndicBERT/IndicConformer/IndicTrans2 acquisition and runtime checks; optional fine-tuning only with measured value.
- Independent Gujarati, multilingual, audio and screenshot evaluations; source drift and ongoing monitoring.
- PhishTank/URLhaus access/freshness and dated Tranco identification where available.
- Investigation workflow and campaign confirmation beyond the implemented demonstration scope.
- Generative copilot provider/model selection, authorized retrieval, factual citations and uncertainty evaluation. E5 is not a generative model.
- Dedicated document/transaction datasets or analysis requirements, if these broader PRD modalities are implemented later.

Completion report must distinguish finalized classifier artifacts, operational application features, unvalidated capabilities, and blocked components. A deadline or a documentation checklist is not completion evidence.
