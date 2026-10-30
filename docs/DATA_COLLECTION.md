# Additional data and synthetic examples

Updated 2026-10-30. Current resources are enough to begin URL/message/email/transcript baselines. They do not validate the full Gujarati, screenshot, audio, and campaign workflow. Start baseline notebooks now and collect targeted evaluation data alongside development; do not delay for indiscriminate large downloads.

## Proposed collections

These counts are initial planning targets, not statistical guarantees or completed data. Natural examples require suitable permission and privacy handling. Human review does not turn synthetic or scripted examples into natural observations.

1. Gujarati/mixed-language evaluation: initially 300-500 reviewed messages spanning Gujarati script, romanized Gujarati, Gujarati-English, benign communication and scams. An earlier discussion mentioned a longer-term 500-1,000-example Gujarati gold set; use 300-500 as an initial milestone and expand with coverage/error analysis. Cover KYC, OTP, UPI, courier, digital arrest, investment, jobs, electricity and benign banking/government communication. Preserve independently sourced versus authored/generated provenance.
2. Legitimate lookalikes: initially 200-300 examples of actual or clearly labelled authored payment reminders, account alerts, delivery messages, promotions, and discussions of scams. Measure whether keyword-driven models falsely flag legitimate content. Separate development examples from locked evaluation examples.
3. Screenshots: initially 100-200 English/Hindi/Gujarati images with exact reference text and labels, varying layout, crop, compression, script mixture, and blur. Render fictional images for development; report separately sourced real screenshots separately. Evaluate OCR character/word errors, important URL/phone extraction, and downstream classification changes. No image fraud classifier is required initially.
4. Audio: initially 50-100 consented recordings with corrected transcripts, multiple speakers/languages/accents/noise conditions. Actor-scripted and TTS samples are development fixtures with explicit origin labels. Measure speech word/character errors, important entity retention, and downstream detection. This is an evaluation collection, not sufficient training data for a speech recognizer from scratch.
5. Correlation: initially 20-30 fictional cases with messages/URLs/emails/transcripts, expected indicator links, timestamps, and expected unrelated pairs. Include unrelated evidence sharing a brand or phrase. Validate exact matching, similarity thresholds, entity linking, and false campaign joins. These fixtures support integration tests/demo claims, not real-world campaign accuracy claims.

## Synthetic augmentation policy

Run baseline evaluation first; generate targeted additions for measured gaps: underrepresented languages/categories, transliteration/code switching, spelling variants, legitimate lookalikes, and OCR corruption. Existing ScamShield already contains synthetic sources; more volume alone is not the priority.

Record stable ID, text/media hash, source/origin (natural, human-authored, LLM-generated, translated, TTS, rendered), source permission/license, language, original/canonical labels, scenario/template family, generator/model/version/prompt reference, reviewer, review status, and partition. Preserve uncertain labels for review. Use fictional contact/payment identifiers for invented cases and label sample reports/cases fictional.

Split source examples or scenario families before augmentation. Keep a parent message and all paraphrases/translations/images/audio renderings in the same partition. Do not generate train examples from locked test material or use inspected final-test errors to keep tuning while still calling that set untouched. Synthetic stress tests must be reported separately from independent natural examples. Synthetic or balanced tests do not establish deployment prevalence/calibration.

## Storage proposal and priorities

Keep reviewed Gujarati evaluation under `Resources/datasets/gujarati_gold/`; other new original collections may use `Resources/datasets/project_specific/` with provenance manifests. These are proposed collections; currently the Gujarati folder is empty and project-specific collections have not been created. Store cleaned derivatives/splits under processed/ and splits/ as specified in ML_TRAINING.md.

Tonight's priority is honest baseline model artifacts and identified limitations, not an unreviewed mass-generation exercise. Independent multilingual/media benchmarks, consented audio collection, and broader real-world validation continue beyond tonight. Synthetic fixtures can support the weekend demonstration, but never substitute for claims about actual fraud investigations.
