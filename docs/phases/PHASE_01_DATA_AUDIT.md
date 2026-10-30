# Phase 01: environment, data audit, and fixed splits

Status: initial environment and audited-data checkpoint complete, with documented heuristic/source limitations. Evidence and exact counts: [ML_PROGRESS](../ML_PROGRESS.md). Data version audit_20261030T103859Z; notebook 01 individually executed/reviewed cells; full artifact/hash/isolation checks and 26 tests passed. Proceed to Phase 02 model training. Detailed rules: [ML_TRAINING](../ML_TRAINING.md), [DATA_RESOURCES](../DATA_RESOURCES.md), [DATA_COLLECTION](../DATA_COLLECTION.md), [environment evidence](../ENVIRONMENT_CHECK.md).

## Exact first work

- [ ] Create repository ml/notebooks, ml/src and ml/configs; preserve downloaded paths.
- [x] Prepare and execute `00_environment_and_inventory.ipynb` one code cell at a time; inspect/save both code-cell outputs and run four checkpoint tests. Base Anaconda, 20 data files, classical smoke and offline E5 load passed. FastText/OCR runtimes remain missing and gated models remain unavailable; complete loadability is not claimed.
- [ ] Prepare `01_data_audit_and_splits.ipynb` using shared loaders; keep reusable preprocessing outside notebook cells.

All following notebooks must use the same explicit cell-output review process, then relevant unit tests. Notebook 00 tests do not replace future label/normalization/group-leakage tests.

## Audit checklist

- [ ] Persist source IDs, raw/canonical labels, language, origin (natural/synthetic/unknown), record fingerprints, and rejection reports.
- [ ] Map PhiUSIIL 0=phishing/1=legitimate explicitly. Recompute URL-only features; exclude FILENAME and unavailable website/label-derived features.
- [ ] Preserve ScamShield's twelve intents and five social-engineering labels. Its is_scam includes general spam; do not publish it as pure fraud probability.
- [ ] Check UCI/Hinglish/ScamShield/call-source overlap and published split leakage. Inspect related email variants and URL-source overlap.
- [ ] Investigate TREC_05/TREC_06 missing-label/parser-boundary anomalies; quarantine unresolved examples instead of guessing labels. Confirm per-corpus spam/phishing semantics.
- [ ] Build duplicate/template groups, registrable-domain groups, and conversation/thread groups where available. Group parents and synthetic derivatives together across all tasks.
- [ ] Reserve independent final holdouts; choose email source holdout after the audit. Mendeley external_test is a candidate, not certified independence.
- [ ] Save split/fold manifests and hashes under external Resources/splits and cleaned outputs under Resources/processed.

## Splitting and exit gate

Use five-fold stratified grouped validation for inexpensive models only when enough groups support it; keep the final test outside all tuning. Initial ScamShield train/val/test roles remain fitting/threshold selection/final test subject to the leakage audit. A phishing-only set cannot measure false-positive behaviour. Do not invent final usable sample counts before cleaning.

Exit requires documented label mappings, usable/quarantined counts, class/source/language distributions, overlap results, and reproducible partitions. Data collection targets are separate prospective work; synthetic volume cannot replace these checks. Next: [Phase 02](PHASE_02_MODEL_FINALIZATION.md).
