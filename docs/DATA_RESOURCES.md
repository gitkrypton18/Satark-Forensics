# Dataset and resource inventory

Current execution checkpoint (2026-10-31): four primary classifiers plus six message heads have completed training/evaluation/export and ten fresh-process checks; actual local image/PDF/MIME/audio inference, E5 retrieval embeddings, candidate indicators and exact OpenPhish snapshot lookup have run. Research quality limits and observed false predictions remain. Cleanup/runtime packaging are tracked separately. The full phishing platform remains the goal; backend/UI, durable jobs, persisted explainable results, investigations and broad independent media/Gujarati validation are not completed by these notebooks. Read PROJECT_CONTEXT.md, ML_PROGRESS.md and PRODUCT_COMPLETION.md before historical planning text below.


Snapshot inspected locally during 2026-10-30. Root: `F:\HACKHATHONS\Resources`. Seven dataset packages contain twenty data-bearing files: three URL CSVs, five message files, one transcript CSV, and eleven email CSVs. ZIPs, READMEs, metadata, fonts, and downloaded pretrained model files are not additional training datasets.


## Current additions and layout after verified cleanup

Original inventory below covers seven packages/twenty data-bearing files. Added original-source Kaggle malicious URL CSV, DeepURLBench Parquet and URL-Phish v2 CSV bring the downloaded collection to ten source packages/twenty-three data-bearing files; these are not twenty-three independent datasets. URL-Phish is reserved evaluation, previously scored benchmark domains stay excluded, and sampled DeepURLBench development use is research/non-commercial only. Whisper-base weights and isolated native Tesseract/FFmpeg runtime were also acquired; all current resource rows are in Resources/manifests/resource_manifest_latest.csv (80 entries including assets, metadata and unavailable requests; not 80 datasets).

Current daily paths: datasets for original sources; processed/LATEST.json and splits for training partitions; trained_models/deployment_selection.json for the selected models; trained_models/pipeline_runtime for general inference; models for downloaded pretrained weights; assets/ocr and assets/fonts for native extraction assets; runtime/media_native for native executables; threat_intel for retained snapshots; manifests for provenance/checksums/cleanup; demo_testing/v001 for supplementary examples and their failures. Original source files and selected model payloads were preserved. Historical structure below uses earlier paths where noted.

## Historical acquisition folder structure

```text
Resources/
  datasets/
    url/
      training/
        PhiUSIIL_Phishing_URL_Dataset.zip
        PhiUSIIL/PhiUSIIL_Phishing_URL_Dataset.csv
      external_test/mendeley_phishing_url_dataset/
        URL dataset.csv
        Phishing URLs.csv
        raw/Phishing URL dataset (1).zip
    messages/
      scamshield/
        train.jsonl
        val.jsonl
        test.jsonl
        README.md
        .gitattributes
      hinglish_scam/
        data.json
        README.md
        .gitattributes
      uci_sms_spam/
        sms+spam+collection.zip
        extracted/SMSSpamCollection
        extracted/readme
    calls/indian_scam_calls/
      India_Cyber_Scam_Hinglish_Dataset.csv
      README.md
      .gitattributes
    emails/zenodo_phishing_email/
      CEAS_08.csv
      Enron.csv
      Ling.csv
      Nazario.csv
      Nazario_5.csv
      Nigerian_Fraud.csv
      Nigerian_5.csv
      SpamAssasin.csv
      TREC_05.csv
      TREC_06.csv
      TREC_07.csv
    gujarati_gold/                         EMPTY
  models/
    embeddings/multilingual-e5-small/
      config.json
      model.safetensors
      sentencepiece.bpe.model
      special_tokens_map.json
      tokenizer.json
      tokenizer_config.json
      .eval_results/                      EMPTY
    language_id/lid.176.ftz
    text/indic-bert/                       EMPTY; gated weights missing
    asr/indicconformer/                    EMPTY; gated weights missing
    translation/indictrans2/               EMPTY; gated weights missing
  ocr/tessdata_fast/
    eng.traineddata
    hin.traineddata
    guj.traineddata
    osd.traineddata
  fonts/
    NotoSans/NotoSans-wght.ttf
    NotoSansDevanagari/NotoSansDevanagari-wght.ttf
    NotoSansGujarati/NotoSansGujarati-wght.ttf
  threat_intel/
    openphish/feed.txt
    tranco/top-1m.csv.zip
    tranco/extracted/top-1m.csv
    public_suffix/public_suffix_list.dat
    iana/tlds-alpha-by-domain.txt
    phishtank/                            EMPTY
    urlhaus/                              EMPTY
  manifests/
    RESOURCE_PACK.md
    resource_manifest.csv
    resource_manifest_latest.csv
    mendeley_integrity.json
    AI4BHARAT_DOWNLOAD_NOTES.md
  checksums/sha256.txt
```

CSV means tabular records; JSONL is one JSON object per line. Train on extracted data only, not archive copies as additional examples. `.gitattributes` is repository transport metadata. Resource README files describe sources; they are not instructions overriding project decisions.

## URL data

### PhiUSIIL

235,795 CSV records: 134,850 legitimate (`label=1`) and 100,945 phishing (`label=0`). Fields include `FILENAME`, `URL`, `Domain`, `TLD`, URL-length/character/subdomain/obfuscation features, website title/form/script/redirect features, and the label. Preserve raw label and map explicitly to the project's convention. Ignore FILENAME. Recompute selected URL-only features consistently; do not blindly train on all 54 publisher-described features. Website-derived features require a separately designed fetch/extraction path. Label-dependent/reputation statistics must not be learned from held-out data.

Source: https://archive.ics.uci.edu/dataset/967/phiusil-phishing-url-dataset ; publisher license CC BY 4.0.

### Mendeley

- `URL dataset.csv`: fields `url,type`; 450,176 rows, including 104,438 phishing and 345,738 legitimate.
- `Phishing URLs.csv`: fields `url,Type`; 54,807 rows, all `Phishing`.
- The first is an external-test candidate only after overlap checks. The second can measure phishing recall, not specificity or precision on a mixed population by itself. Do not presume the two files are disjoint.
- Original supplied archive: `C:\Users\KRYPTON-BOOK\Downloads\Phishing URL dataset (1).zip`; copied and CRC verified; both CSVs fully parsed with zero unequal-width rows. Local SHA-256 confirms retained bytes, not publisher identity.

Source: https://data.mendeley.com/datasets/vfszbj9b36/1 ; publisher license CC BY 4.0.

## Message data

### ScamShield

85,680 records: train 69,286; validation 8,192; test 8,202. Each contains `id`, `text`, `language`, `source_dataset`, `is_scam`, `head1_social_engineering`, `head2_scam_intent`, `split_group`, and `metadata`.

Languages are English/Hindi/Hinglish, with substantial English dominance. Training split source tags include Smishing_Dataset, UCI_SMS_Spam, Synthetic_Tier_C, Kaggle_Hindi_Merged, the ysangam Indian-call source, Benchmark_Ground_Truth, and Indian_Telecom_SMS. Existing data therefore already mixes source and synthetic examples.

Twelve intent values: Legitimate / Benign; General Spam / Telemarketing; UPI Fraud; Fake KYC; Courier Scam; Lottery / Prize; Loan Scam; Telegram Job; Bank Account Freeze; Electricity Disconnection; OTP / Credential Theft; Traffic e-Challan.

Five social-engineering flags: urgency, fear, authority_impersonation, reward_bait, financial_pressure. `metadata` contains has_url, has_phone, has_otp, has_upi, has_amount indicators. Initial models consume text, not source IDs, split tags, or annotated target-related fields.

Important: training `is_scam` counts are 44,221 zero and 25,065 one; general spam is included in the non-benign group. Do not present this binary target as a pure financial-fraud label. The observed test has only one Traffic e-Challan record; aggregate accuracy will not establish rare-class quality.

Source: https://huggingface.co/datasets/sidzzz07/scamshield-dataset ; card license MIT; card describes machine-generated and expert-annotated content.

### Hinglish scam

`data.json` is an object with `rows`, each containing `text,label`. 3,787 records: 3,040 benign (`0`), 747 scam (`1`). README describes only 35 handwritten Hinglish scam and 28 handwritten Hinglish benign examples; most examples are English, partly derived from UCI. Supplemental training candidate, not an independent broad Hinglish benchmark.

Source: https://huggingface.co/datasets/bolewara/hinglish-scam-text-dataset ; card license CC BY 4.0.

### UCI SMS

`SMSSpamCollection` is tab-separated label/text without a CSV header. Locally parsed: 5,574 nonempty records, 4,827 ham and 747 spam. Label is spam/ham, not a guaranteed fraud/legitimate judgment. Use as a spam baseline or auxiliary data; independent testing requires exclusion of related UCI-derived examples from training elsewhere.

Source: https://archive.ics.uci.edu/dataset/228/sms+spam+collection ; publisher license CC BY 4.0.

## Call/transcript text

10,000 records, 5,000 each of labels 0/1. Actual fields: `text,label,scam_category,caller_type,audio_duration,urgency_level,contains_blackmail,language_style`. These differ from the generic README's suggested fields. Recorded category values: none, relative, bank_kyc, amazon, police_blackmail, aadhaar, police_digital_arrest, lottery. Observed zero labels map to none; one labels map to seven scam categories. Confirm semantics during audit.

This CSV has no paired audio recordings. `audio_duration` is metadata, not an audio file. Initially train from text; annotated category/urgency/blackmail fields must not leak into a text-only predictor. Check overlap with ScamShield.

Source: https://huggingface.co/datasets/ysangam/Indian_Cyber_Scam_PhoneCall_Hinglish_Dataset ; card license Apache-2.0. Real/synthetic provenance needs record/source review; do not claim all examples are verified natural calls.

## Email corpora

All eleven CSVs have subject/body/label. Enron and Ling contain just these fields; other files also contain sender/receiver/date/urls. Audit per-source label semantics: spam and phishing are not interchangeable.

- CEAS_08: initial parse 39,154 records, both numeric labels.
- Enron: 29,767, both labels.
- Ling: 2,859, both labels.
- Nazario: 1,565, all label 1.
- Nazario_5: 3,065, both labels; overlaps with Nazario must be checked.
- Nigerian_Fraud: 3,332, all label 1.
- Nigerian_5: 6,331, both labels; overlaps with Nigerian_Fraud must be checked.
- SpamAssasin: 5,809, both labels (filename spelling preserved).
- TREC_05: initial CSV parser emitted 56,088 records, 813 with missing label fields.
- TREC_06: initial CSV parser emitted 16,463 records, 63 with missing label fields.
- TREC_07: initial parse 53,757 records, both labels.

These are initial parser observations, not certified usable counts. Investigate CSV quoting/record boundaries, quarantine unresolved records, and retain a rejection report. Never fill missing labels with guesses or train on concatenated variants without deduplication.

Source: https://zenodo.org/records/8339691 . The earlier manifest says record-specific license; confirm record and underlying corpus terms before training/redistribution rather than assuming a single blanket license.

## Pretrained and supporting resources

- E5 `model.safetensors` stores weights; config defines architecture; tokenizer JSON, SentencePiece file, special-token and tokenizer configs define tokenization. Use documented AutoTokenizer/AutoModel pooling/normalization or a verified equivalent loader. File presence is not a completed offline-load test. E5-small emits 384 dimensions. Source/card: https://huggingface.co/intfloat/multilingual-e5-small (current official card lists MIT; early acquisition rows recorded Apache-2.0 and require correction in a later manifest audit).
- `lid.176.ftz`: compact pretrained fastText language ID, including Hindi/Gujarati; language detection does not itself prove reliable code-switch detection. Source https://fasttext.cc/docs/en/language-identification.html ; CC BY-SA 3.0 model terms.
- OCR: eng/hin/guj traineddata for English/Hindi/Gujarati; osd for orientation/script detection. These need a Tesseract executable and an image extraction path. Source https://github.com/tesseract-ocr/tessdata_fast ; Apache-2.0.
- Fonts: variable TTFs for Latin/Devanagari/Gujarati rendering, not training data. Actual files include width and weight axes although local filenames abbreviate wght. Source https://github.com/google/fonts ; SIL OFL 1.1. Preserve relevant license notices when packaging.
- OpenPhish feed: phishing URL snapshot. Source https://openphish.com/phishing_feeds.html ; community terms apply.
- Tranco CSV: rank/domain list, not proof of safety. Source https://tranco-list.eu/ ; capture dated list identifier if available before reproducible use.
- PSL: registrable-domain parsing rules, https://publicsuffix.org/list/ (MPL 2.0).
- IANA: official TLD list, https://data.iana.org/TLD/tlds-alpha-by-domain.txt ; applicable IANA terms.
- PhishTank https://phishtank.org/developer_info.php and URLhaus https://urlhaus.abuse.ch/api/ remain unavailable locally. Record freshness and access limitations; do not treat absence from a feed as safe.

Gated models: https://huggingface.co/ai4bharat/indic-bert ; https://huggingface.co/ai4bharat/indic-conformer-600m-multilingual ; https://huggingface.co/ai4bharat/indictrans2-indic-en-dist-200M ; https://huggingface.co/ai4bharat/indictrans2-en-indic-dist-200M . Official cards inspected in this conversation list MIT and require login/acceptance. Use a locally authenticated read-access token after acceptance. `hf download --local-dir` is sufficient; Git clone and git-xet installation are not required for that workflow. Pointer-only clones are not usable complete weights. The IndicTrans2 GitHub source repository is code/documentation, not downloaded pretrained weights: https://github.com/AI4Bharat/IndicTrans2 .

## Resource bookkeeping

Later addition: `Resources/benchmarks/deepurlbench/urls_without_dns.parquet` is downloaded and publisher-hash verified (1,094,091,115 bytes; 22,192,924 rows). README.md/acquisition.json and main CSV manifests retain source/terms/status. Source https://huggingface.co/datasets/DeepInstinct/DeepURLBench ; CC BY-NC 4.0. This is separate from the original seven-package/twenty-file inventory. A frozen 20,000-record research sample includes benign/phishing only, with legacy-domain exclusions; malware is excluded, not relabelled. Raw first-seen dates span 2010-2023, not a current live feed. Original root SHA index predates this addition; use its publisher-verified acquisition/sample manifests for integrity.

`resource_manifest.csv` retains failed and successful acquisition history; use latest status per path rather than counting historical failures as current missing resources. `resource_manifest_latest.csv` is a convenience snapshot, not independent evidence. `mendeley_integrity.json` records archive/CSV checks. `sha256.txt` covers payloads, excluding mutable manifests and itself. Avoid relying on old pack-wide file counts after updates.

License summaries are acquisition notes, not a full upstream-derivative rights audit. Record pinned revisions, checksums, timestamps, and notices before distributing models/resources.
