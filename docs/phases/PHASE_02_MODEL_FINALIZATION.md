# Phase 02: model and inference finalization

Status updated 2026-10-31: four primary research classifiers and six message heads are trained, evaluated, saved and verified in fresh processes. The lightweight runtime has 96 passing tests, measured resident-process latency, and a standalone `pipeline_runtime_v002` package. General local media inference also runs. Final product requirements remain separate; do not infer broad production accuracy from this milestone. See [ML_PROGRESS.md](../ML_PROGRESS.md), [ML_TRAINING.md](../ML_TRAINING.md), [PRODUCT_COMPLETION.md](../PRODUCT_COMPLETION.md).

## Observed model results

- [x] URL: url_20261030T182659852602Z, source-balanced fixed hash features and SGD; five grouped folds per candidate. Independent author-source n=13,928 macro-F1 0.889915, accuracy 0.889934, benign FPR 0.096783. Threshold 0.6; protocol diagnostic zero flips. Research/non-commercial only. Earlier URL models remain rejected.
- [x] Message: message_20261030T142145689182Z, word/character TF-IDF logistic regression; internal test n=9,272 macro-F1 0.955542. TF-IDF retained after matched development comparison against frozen E5. No independent natural Gujarati validation.
- [x] Intent/social heads: all six trained/exported. Intent test macro-F1 0.909442; social-head results are in each model card. Rare intent support and financial-pressure performance are limitations. Twelve intent labels do not cover every scam scenario.
- [x] Email: email_20261030T142845062199Z; source-external n=6,051 macro-F1 0.839783 versus internal 0.928175. Label is ham/unwanted (spam/phishing mixture), not a pure phishing probability. Benign fictional email false alarms remain visible.
- [x] Transcript: transcript_20261030T144554076880Z; perfect internal scores on only 62 records, nine benign. Provisional limited/template corpus, not real-call accuracy.
- [x] Pretrained E5: actual offline normalized 384-dimensional encoder, query/passage prefixes and batching checks; no fraud/campaign confirmation claim.
- [x] Media adapters: actual native Tesseract image and PDF OCR, native PDF text, local MIME email parsing, native FFmpeg WAV/MP3 decoding and local Whisper-base generation; routed through saved classifiers. Functional fixtures only, classification mistakes preserved.
- [x] All ten classifier bundles: exact labels/thresholds/checksums/pinned source and fresh-process offline reload verification in notebook 06.
- [x] General indicator/reputation path: source-offset candidate extraction and checksum-verified exact OpenPhish snapshot lookup. Model/reputation results remain separate; no match is not safe, freshness unknown, PhishTank/URLhaus unavailable.
- [x] FastText language ID runtime: isolated compatible Python 3.11 runtime, verified English/Hindi/Gujarati predictions and uncertainty behavior; it is evidence only, not fraud accuracy.
- [ ] IndicBERT/IndicConformer/IndicTrans2: selected weights still gated/unavailable; never called installed/finalized.
- [ ] Independent authentic Gujarati, screenshot, real-call and pure phishing-email validation; collect targeted data, do not replace with fictional examples.

## Artifact and acceptance contracts

The registry at Resources/trained_models/deployment_selection.json names the selected run directories, not a generic placeholder v001. Each bundle preserves preprocessing, weights, labels, validation threshold, CV/validation/final metrics, source/split fingerprints, environment, model card and checksums. Custom code is pinned for portable reload. Scores are explicitly uncalibrated. Requests use saved artifacts and never trigger training. The refreshed standalone package is `Resources/trained_models/pipeline_runtime_v002`; the earlier v001 package remains preserved.

Notebook 07 owns post-export conservative cleanup, supplementary judge materials and standalone runtime packaging; its completed outputs are required before claiming that work finished. Notebook outputs and experiment files preserve failures instead of erasing them. Full application work requires [Phase 03](PHASE_03_BACKEND_INTEGRATION.md) and later UI/persistence/investigation acceptance; demo examples are not the project.
