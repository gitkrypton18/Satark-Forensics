# Tonight and Friday-Sunday delivery plan

> **Status note (2026-10-31)**: this plan and its dates are historical. The classifiers, backend, authentication, jobs, frontend, Docker images and branding it schedules now exist; remaining work is listed in the [README](../README.md) limitations and in [BACKEND.md](BACKEND.md) section 2 and [DEPLOYMENT.md](DEPLOYMENT.md) describe what is implemented and verified today.

Current execution checkpoint (2026-10-31): four primary classifiers plus six message heads have completed training/evaluation/export and ten fresh-process checks; actual local image/PDF/MIME/audio inference, E5 retrieval embeddings, candidate indicators and exact OpenPhish snapshot lookup have run. Research quality limits and observed false predictions remain. Cleanup/runtime packaging are tracked separately. The full phishing platform remains the goal; backend/UI, durable jobs, persisted explainable results, investigations and broad independent media/Gujarati validation are not completed by these notebooks. Read PROJECT_CONTEXT.md, ML_PROGRESS.md and PRODUCT_COMPLETION.md before historical planning text below.


Updated 2026-10-30, Asia/Calcutta. Friday: 2026-10-30; Saturday: 2026-10-31; Sunday: 2026-11-01. The user is free all three days. **Latest correction: finalize all models before tonight, not spread initial model work across the weekend.** This supersedes the earlier proposal to spend Friday mostly on auditing and defer model completion.

## Meaning of model finalization

Tonight's target is ready-to-integrate, versioned classifier bundles for URL, message, email, and transcript tasks, plus message intent/social-engineering outputs where labels support them. For each, select a baseline, train with audited inputs, evaluate against frozen partitions, save preprocessing/weights/labels/thresholds/provenance, and verify predictions after reloading offline. Report unsupported classes, provisional outputs, and failed/blocked models explicitly.

Pretrained components are a separate checklist: E5 encoder, fastText language ID, and OCR packs are downloaded but still need runtime/load checks. IndicBERT, IndicConformer, and IndicTrans2 weights are gated and missing. There is no recorded-audio corpus locally to train speech recognition, and no selected generative copilot model. Do not imply all multimodal/translation/copilot capabilities are trained or validated tonight. Access approval, hardware, label quality, and runtime are genuine dependencies; completion cannot be guaranteed by a schedule.

## Exact next step

Follow [the phase index](phases/README.md) for individual deliverables and completion checklists. Phase 01 and Phase 02 both belong to tonight's target; phase numbering must not postpone model work to another day.

Prepare `ml/notebooks/00_environment_and_inventory.ipynb` and shared loaders/configuration. Verify hardware/runtime, resource paths, hashes, model loadability, and dependency compatibility. Immediately follow with `01_data_audit_and_splits.ipynb` to freeze labels, quarantine malformed email records, resolve source overlap, assign duplicate/template/domain groups, and save train/validation/test/fold manifests. Training should then proceed today without waiting for optional gated models.

## Friday: all classifier work targeted for tonight

1. Inventory and audit first; bound exploratory effort but do not skip leakage/label checks. Select usable audited email corpora while documenting unresolved TREC records.
2. Run URL and message baselines first; run email and transcript baselines as soon as their cleaned splits are available. Independent training jobs may run concurrently if memory permits. Avoid resource contention and unbounded searches.
3. Use five grouped folds for inexpensive baselines where class/group support permits. Rare-class or expensive fine-tuning exceptions must be documented. Compare a small number of candidates; classical models do not require gated IndicBERT.
4. Compare frozen-E5 text features if the encoder loads and throughput permits. Optional IndicBERT fine-tuning must not prevent exporting a sound baseline.
5. Freeze thresholds, export all selected bundles, record CV/validation/final-test metrics and environment, and reload each bundle for prediction consistency. Mark each task ready/provisional/failed/blocked based on evidence.
6. Publish run IDs, paths, evaluation limitations, missing model-access items, and exact Saturday integration inputs in PROJECT_CONTEXT.md. Do not report failed/unsupported heads as complete to meet tonight's target.

No exact hour/runtime is committed before hardware and data checks. Do not silently abandon audit/reload tests in order to claim all models finalized. Dataset size alone does not establish deployable performance.

## Saturday: connect finalized artifacts to the application

- Implement persistence migrations for accepted evidence, jobs, observations, entities, assessments, model provenance, and audit needs within the existing architecture.
- Add configurable read-only paths and inference adapters for validated model bundles; use the same preprocessing as training.
- Implement durable background analysis orchestration, job states, retries, and partial-failure reporting. Queue technology remains an implementation choice, not an installed dependency claim.
- Deliver real message-plus-URL intake through API and worker to stored explainable results. Preserve classifier scores, rules, and feed evidence separately.
- Connect the frontend to real API state, with progress, errors, uncertain/review results, and reloadable assessment pages.

## Sunday: multimodal workflow, verification, demonstration

- Add screenshot OCR and email ingestion through the same pipeline; compare extracted text/indicators with references.
- Add authorized similarity search/exact entity matching and a small fictional linked-case demonstration. Similarity does not confirm a campaign.
- Integrate call transcription only if approved weights and runtime checks are available; otherwise clearly demonstrate transcript-text analysis and expose audio as unavailable.
- Exercise legitimate examples, rare categories, retries, missing feeds/models, malformed uploads, restart/reload behaviour, and stored provenance through the visible UI.
- Produce evidence-backed completion notes, known limitations, model versions, and next steps. Copilot, broad real-world validation, translation, or unsupported product modalities remain explicitly incomplete when not delivered.

## Acceptance evidence and context upkeep

Models: reproducible split/configuration, evaluation report, versioned complete bundle, trusted checksum, offline reload/prediction check. Application: real UI submission, persistent job/result, source-linked reasons, recoverable failures, and visible reload. Fake responses or a successful build alone do not establish either outcome.

After each milestone, update PROJECT_CONTEXT.md and relevant documents with observed status. The plan is authorization context and sequencing, not evidence of implementation. Initial documentation creation did not implement notebooks or classifiers. Subsequent progress: notebook 00 was created, executed code cell by code cell with output inspection, and passed four checkpoint tests; see ENVIRONMENT_CHECK.md. Data audit/splits, classifier training, application inference infrastructure and synthetic collections remain pending. Execute subsequent notebooks one cell at a time, record each output, and run relevant unit tests before advancing.
