# Model training, evaluation, and saved artifacts

Latest user requirement: keep detection lightweight and responsive using classical TF-IDF/logistic/linear URL models; no heavy DL fraud algorithms in default inference. Channel/scenario boundaries and model mapping: [PHISHING_SCOPE.md](PHISHING_SCOPE.md). Prioritize bank/KYC/credential/payment phishing. This does not waive failed quality checks or complete the broader application.


Current execution checkpoint (2026-10-31): four primary classifiers plus six message heads have completed training/evaluation/export and ten fresh-process checks; actual local image/PDF/MIME/audio inference, E5 retrieval embeddings, candidate indicators and exact OpenPhish snapshot lookup have run. Research quality limits and observed false predictions remain. Cleanup/runtime packaging are tracked separately. The full phishing platform remains the goal; backend/UI, durable jobs, persisted explainable results, investigations and broad independent media/Gujarati validation are not completed by these notebooks. Read PROJECT_CONTEXT.md, ML_PROGRESS.md and PRODUCT_COMPLETION.md before historical planning text below.


Updated 2026-10-30. This is the agreed direction and proposed implementation plan, not evidence that training has run. Latest deadline: model finalization tonight; see [DELIVERY_PLAN.md](DELIVERY_PLAN.md). Resource facts: [DATA_RESOURCES.md](DATA_RESOURCES.md).

## Tasks and model choices

Five immediate input types are URL, message, email, screenshot, and audio. Screenshot OCR and audio transcription feed text analysis; they do not require separate image/audio fraud classifiers initially. Documents and transactions remain broader product scope without a dedicated training corpus identified in this resource pack.

Initial classifier families to finalize: URL, message, email, and transcript. Select evidence-backed models independently for each task rather than combine every dataset into one training run.

- URL: reproducible lexical/domain features plus logistic-regression baseline and one practical tree-based candidate. Use URL-only features first; no webpage crawling required for the first model. More complex candidate/library choice follows environment checks.
- Message: word/character TF-IDF plus logistic regression; compare frozen E5 embeddings plus a classifier if offline loading and throughput permit. Audit labels for benign/general spam/scam distinctions. Preserve the twelve source intent categories; train fine-grained intent only where supported and report rare classes separately.
- Social-engineering flags: five binary targets, potentially co-occurring. Fit simple separate or multilabel heads using message text, if annotation audit passes. They are additional outputs, not five unrelated datasets.
- Email: subject/body TF-IDF baseline plus URL evidence at inference. Per-source label semantics determine whether an output is spam, phishing, or another classification; do not silently equate them. Structured headers are optional features only when available consistently at inference.
- Transcript: text classifier using transcript CSV labels/categories, with independent grouped evaluation after cross-source overlap checks. Compare with shared message-model performance to determine whether a separate trained model helps; any shared implementation must still report transcript-specific evaluation and limitations.
- Do not train a speech recognizer or translator from scratch. Those are pretrained adapters: local Whisper-base is now available and tested; selected Indic ASR/translation weights remain gated/missing.

No accuracy or production-quality target is guaranteed from dataset size. Model choice depends on held-out precision/recall, false alarms, calibration, runtime, and source/language generalization. Avoid heavy hyperparameter searches before useful baselines exist.

## Targets and category mappings

- URL: canonical output benign/phishing, retaining PhiUSIIL's original inverse numeric convention (`1` legitimate, `0` phishing).
- Messages: preserve 12 ScamShield intents listed in DATA_RESOURCES. For coarse classification, map benign/general spam/scam explicitly. `is_scam` is a source non-benign label, including general spam, not a pure fraud target.
- Social engineering: urgency, fear, authority_impersonation, reward_bait, financial_pressure.
- Transcripts: none plus relative, bank_kyc, amazon, police_blackmail, aadhaar, police_digital_arrest, lottery. Do not assume equivalence to the message taxonomy without a documented mapping.
- Email: audit meaning of numeric labels per corpus before choosing a common target.
- Preserve uncertain/ambiguous annotations for review; do not fabricate hard labels. Rare categories may need a broader output or explicitly provisional head. Do not advertise unsupported fine-grained classes as validated.

## Data preparation and assignment

Original files remain unchanged. Assign stable record IDs with source, raw label, canonical label, language, natural/synthetic/unknown origin, and content fingerprint. Normalize carefully while preserving original text/URL. Detect exact duplicates and near-duplicate/template families across all datasets before assigning partitions.

Proposed source allocation:

1. PhiUSIIL: grouped development and internal test partitions. Mendeley mixed CSV: external test candidate after source/domain/duplicate checks. Phishing-only CSV: disjoint recall stress test where possible; not a full two-class evaluation.
2. ScamShield train: model fitting and inner validation. Published val: threshold and final development checks. Published test: locked final evaluation. Audit published boundaries and group leakage first; if reconstructed, preserve the original assignments and publish why/versioned replacements.
3. Hinglish: supplemental development data after excluding overlap with all holdouts. UCI: spam benchmark/auxiliary data; independence requires removal of overlapping UCI-derived examples from training.
4. Transcript CSV: grouped development/validation/test after linking its overlapping examples to ScamShield. Holdout examples cannot train another component in the evaluated pipeline.
5. Email: clean/quarantine malformed rows and confirm labels; deduplicate corpus variants, then select source holdout(s) and grouped internal partitions. Named external corpus selection is not finalized until this audit.

Do not announce exact usable training/test counts until cleaning and group feasibility are known. Keep an exclusion/quarantine report, class/source/language distributions, and overlap report. Snapshot feeds by date; do not blindly merge current threat-intelligence URLs into supervised datasets.

## Five-fold validation and final testing

Notebook execution requirement: execute one code cell, inspect and note its output, and only then proceed. After each notebook run the relevant unit tests and integration checks. Fix failures before continuing; do not rely on stale state or an unreviewed run-all. Notebook 00 has now passed this workflow; see [ENVIRONMENT_CHECK.md](ENVIRONMENT_CHECK.md).

Default: five-fold StratifiedGroupKFold on development/training records for inexpensive baselines, subject to sufficient distinct groups per class. Group URLs by registrable domain using PSL; messages by template/duplicate family; emails by duplicate/thread where available; transcripts by conversation/template family. Source tags alone are not adequate grouping of duplicates. Consider source/time holdouts where meaningful and supported by timestamps.

Each fold trains on four parts and validates on one. Fit TF-IDF vocabulary, feature selection, imputers, scaling, resampling, and any learned transformations only on that fold's training records. Frozen, unchanged pretrained embeddings can be cached, keyed by exact model revision and preprocessing; learned embedding fine-tuning stays inside the fold.

Use validation results to select model/settings; report mean and dispersion. Five-fold balancing may be impossible for rare classes; reduce fold count or report limited support rather than invent reliable class metrics. Single fixed train/validation/test runs are acceptable initial transformer experiments; five full fine-tunes are not mandatory tonight.

Keep final tests outside all tuning, threshold selection, augmentation decisions, and error-driven training iterations. Tune/calibrate thresholds on a separate validation/calibration partition or appropriate out-of-fold predictions. Do not refit and then reuse invalid calibration thresholds without revalidation. After selecting the final procedure, freeze the bundle, evaluate final tests, and record results. If test results guide subsequent revisions, that set becomes development evidence and a fresh independent test is needed for new final claims.

References: https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.StratifiedGroupKFold.html and https://scikit-learn.org/stable/common_pitfalls.html .

## Pretrained components

- E5-small: downloaded encoder, not a fraud detector. Initially frozen; 384-dimensional vectors. Pin revision/checksum and implement documented tokenization, pooling, L2 normalization, truncation, and prefixes (query/passage for retrieval; documented query prefix for classification). Evaluate long-email chunking rather than silently classifying only a truncated beginning. Fine-tuning is optional later.
- fastText lid.176.ftz: downloaded language identifier, initially used as-is. Test Gujarati/Hindi/Hinglish and uncertain/code-switched inputs separately.
- Tesseract eng/hin/guj/osd: downloaded OCR data, not a complete installed OCR system or fraud detector. Preserve extracted text, locations, errors, and original screenshot.
- IndicBERT: optional later classifier fine-tuning; gated weights missing. Do not block classical baselines.
- IndicConformer: optional pretrained audio-to-text adapter; gated weights missing. No recorded-audio training corpus exists locally.
- IndicTrans2 distilled: proposed Indic-to-English 200M and English-to-Indic 200M variants; gated weights missing. Translation is optional and must retain original text and provenance.
- No generative investigative copilot model has been selected or validated in this resource pack. E5 is an encoder, not a chat/summary model. Defer provider/model selection and retrieval/citation evaluation to a separate implementation decision.

Model-card reference: https://huggingface.co/intfloat/multilingual-e5-small . Local weights must pass offline-load/inference checks; network fallback must not conceal a missing resource.

## Metrics and completion gates

Report precision, recall, F1 (macro and per class), PR-AUC for defined binary tasks, confusion matrices, support, false alarms, calibration where probabilities are shown, latency, memory, and model size. Slice by language, source, category, natural/synthetic origin, and extraction quality. Separate spam from fraud metrics. Define uncertainty/review thresholds and do not present an arbitrary weighted risk score as a calibrated probability.

A deployment candidate requires a reproducible run, acceptable input/label audit, leak-checked split, valid evaluation, saved complete bundle, checksum, and consistent predictions after reload. Record unsupported classes and unknown/out-of-distribution limitations. Deadline alone is not a completion gate. Independent real-world multilingual/media evaluation remains outstanding even when a baseline bundle is ready.

## Workspace: initial environment notebook created, training work proposed

Keep current resource paths. Add code/notebooks to the existing repository and large outputs outside it:

```text
Satark-Forensics/ml/
  notebooks/
    00_environment_and_inventory.ipynb
    01_data_audit_and_splits.ipynb
    02_url_baselines.ipynb
    03_message_baselines.ipynb
    04_email_baselines.ipynb
    05_transcript_baselines.ipynb
    06_export_and_inference_checks.ipynb
  src/                         reusable loaders/features/training/evaluation
  configs/                     paths, labels, seeds, experiment configuration

Resources/
  datasets/                    existing immutable inputs
  models/                      existing downloaded pretrained components
  processed/                   new cleaned datasets/features
  splits/                      record/group/fold assignments + fingerprints
  embeddings/                  frozen encoder caches
  experiments/                 run IDs, metrics, plots, failures
  trained_models/               our own versioned deployment bundles
```

Notebooks are experiment entry points; reusable functions live in ml/src. Begin inventory/audit now, not after acquiring optional speech/translation weights. Use the same feature/preprocessing implementation for training and backend inference. Pin compatible environments rather than silently changing the API's Python/runtime dependencies to fit a training library.

Executed status: notebooks 00-02 are run, v1 splits are frozen and the first URL artifact is quality-rejected after external failure. Notebook 02a has frozen a new research benchmark sample and is preparing multisource redevelopment. Other created notebooks remain unexecuted until recorded in ML_PROGRESS.md. Use Anaconda base and the scoped overlay in ENVIRONMENT_CHECK.md. An exported failed baseline is not a validated finalized model.

## Saved models and backend handoff

Example scikit-learn bundle under `Resources/trained_models/message_detector/v001/`:

```text
pipeline.joblib              vectorizer/preprocessing plus classifier
labels.json                  class order and exact target definitions
thresholds.json              calibration/review thresholds and scope
metrics.json                 CV, validation, test, support and slices
training_config.json         parameters, seed, code/run reference
data_manifest.json           source checksums, exclusions, split/fold version
environment.txt              interpreter and pinned dependency versions
model_card.md                intended use, sources, caveats, license notes
checksums.sha256             payload integrity
```

Persist only trusted local artifacts. Serialization format is an implementation choice; joblib loads require trusted files and a compatible environment. A transformer export instead includes safetensors/config/tokenizer, label mapping, preprocessing, and the same provenance/reports. Frozen-E5 classifiers must also identify the exact encoder revision, dimension, pooling/prefix/truncation/chunking rules.

Store fold models if useful for reproducibility, but normally deploy a selected final procedure/model, not whichever fold had the highest score. Record versioned model paths and a deployment selection manifest; preserve prior versions for rollback. Mark ready/provisional/failed/blocked status explicitly. The backend loads validated bundles at worker startup and records their versions in every analysis; submissions never launch training. See BACKEND.md.
