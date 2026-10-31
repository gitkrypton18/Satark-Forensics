# External evaluation of the saved models

Measured 2026-10-31 with the deployed models, **no training and no threshold tuning** on any of these sets. Full numbers: `Resources/experiments/external_eval_20261031/report.json` and `Resources/experiments/qr_external_eval_20261031/report.json`. Every dataset has a `PROVENANCE.json` (source, licence, SHA-256, rows, labels, restrictions); rejected candidates and the reasons are in `Resources/manifests/rejected_datasets.json`.

## Results

| Dataset (licence) | Model | Rows evaluated | Recall | Precision | False-positive rate | Notes |
|---|---|---|---|---|---|---|
| Mendeley 1000 QR codes, decoded URLs (CC BY 4.0) | URL | 1,000 | 82.0% | 87.0% | 12.2% | All 1,000 QR codes decode. Benign URLs are top-ranked sites. |
| same, only domains absent from our URL corpus | URL | 799 | 81.6% | 90.0% | 13.2% | |
| pirocheto/phishing-url (CC BY 4.0) | URL | 11,429 | 84.9% | 86.6% | 13.2% | Balanced 50/50. |
| same, only domains absent from our URL corpus | URL | 6,858 | 85.3% | 89.2% | 11.9% | 4,571 URLs share a domain with our corpus. |
| ealvaradob texts, email-like rows (Apache-2.0) | Email | 11,368 | 90.1% | 92.2% | 4.0% | **Not independent** (see below). Accuracy 94.0%. |
| ealvaradob texts, SMS-like rows (Apache-2.0) | Message | 6,296 | 86.8% (scam or spam) | 51.9% | 62.5% | **Not a valid SMS estimate** (see below). Scam-only recall 5.3%, FPR 1.0%. |

## How to read these numbers honestly

- **URL model:** about 85% recall with a 12 to 13% false-positive rate on two independent benchmarks. That false-positive rate is high: roughly one in eight ordinary links would be flagged. Both benchmarks have unrepresentative benign sets (top sites, article pages), so real-world behaviour is unmeasured. This is the main accuracy weakness to work on.
- **ealvaradob texts are contaminated.** The set is compiled from an Enron-derived phishing email collection and the Mendeley smishing set, which our training already uses. Exact duplicates of our corpora (2,335 rows) were removed, but near-duplicates remain, so the email result is optimistic.
- **The SMS-like result is an artefact.** The dataset has no SMS/email column; the 600-character split puts many short benign emails in the SMS bucket, and the message model (trained on SMS) marks them spam. The 62.5% false-positive rate says the message model should not be pointed at non-SMS text, not that it fails on real SMS. A scam-only reading (recall 5.3%) shows the model mostly calls such text "spam" rather than "scam", which is how the three classes are defined.
- **No independent test exists yet** for: legitimate Indian bank/OTP/delivery SMS, Hindi or Hinglish scam text, Gujarati of any kind, or scam-call transcripts. Searches of Hugging Face, Zenodo, Mendeley, GitHub and IEEE DataPort found no openly licensed Gujarati scam corpus and no open English or Hindi vishing transcripts; the only Hindi SMS candidate sits behind an IEEE DataPort login (the owner may download it with their own account if its terms allow).
- Earlier measured weak spots still stand (see [DATA_REQUIRED_FROM_OWNER.md](DATA_REQUIRED_FROM_OWNER.md)): a genuine OTP SMS is rated medium, and benign messages that mention bank, account or UPI were flagged 37.7% of the time on our own validation partition (n=61).

## Indian-language and call sets (added 2026-10-31, second round)

Saved message and transcript models, no training or tuning; exact duplicates of our corpora removed. Report: `Resources/experiments/external_eval_india_20261031/report.json`. Positive = predicted scam or spam. **Every set here is small, synthetic or of uncertain label quality**, so treat these as stress tests, not accuracy estimates.

| Dataset (licence) | Nature | Rows | Recall | Precision | False-positive rate |
|---|---|---|---|---|---|
| anmolshrivastav/scam-ham-india (Apache-2.0) | Indian SMS; mostly overlaps our training sources | 229 | 100% | 98.8% | 2.9% |
| karanverma19 multilingual 120 (Apache-2.0) | Hand-made Hindi/Hinglish/English | 49 | 100% | 60.0% | 64.0% |
| Ridham115 synthetic audited (CC BY 4.0) | LLM-generated, 6 languages | 1,580 | 93.4% | 56.8% | 72.2% |
| 14-language test suite, all languages (MIT) | LLM-generated | 1,399 | 41.0% | 88.3% | 5.4% |
| CloveAI india-spam-sms (MIT) | Undocumented origin and label meaning | 19,230 | 82.2% | 41.7% | 46.7% |
| alusci OTP texts, valid rows as benign (MIT) | Synthetic OTP wording | 9,992 | n/a (labels unreliable) | n/a | 68.6% of valid OTP texts flagged |
| ysangam Hinglish call lines, transcript model (Apache-2.0) | Templated lines, not real calls | 10,000 | 98.6% | 100% | 0.0% |

- **Legitimate Indian messages are the weakness, confirmed again.** Across the synthetic sets, 47% to 72% of benign Indian-style messages (bank debits, OTPs, bill reminders) were flagged. Some of this is label noise, but it matches the earlier 37.7% on our own validation set. The message model cannot yet be trusted on genuine Indian transactional SMS.
- **Non-English scams are missed.** In the 14-language suite (100 rows per language, half scam), scam recall is: English 100%, Hinglish 100%, Hindi 68%, Odia 58%, Telugu 50%, Marathi 38%, Assamese 38%, Kashmiri 36%, **Gujarati 16%**, Punjabi 16%, Malayalam 14%, Tamil 12%, Bengali 20%, Kannada 8%. False alarms stay near zero in those languages because the model rarely flags anything in them. Gujarati here is LLM-generated, so the 16% is a warning sign, not a measurement on real Gujarati. It does show that the Gujarati support currently depends on the rule layer and language detection, not the trained model.
- **The 100%-style call results mean little.** The call lines are templated, and the transcript model has only ever seen similar synthetic text.
- Licence and provenance for each set are in its `PROVENANCE.json`. Rejected sources (including a feed fetched in error and deleted) are in `Resources/manifests/rejected_datasets.json`.

## Third round: real smishing reports, payment SMS, Indic call text (2026-10-31)

Saved models, no training or tuning. Log: `Resources/experiments/external_eval_india2_20261031/raw_output.txt`.

| Dataset (licence) | Nature | Model | Result |
|---|---|---|---|
| **IMC25 smishing reports** (CC BY 4.0) | **Real** public reports, all scams, 24,749 rows after removing overlap | message | Flagged 56.4% overall. English 82.0% (15,516), **Hindi 64.0% (161)**, Italian 31%, French 20%, Dutch 9%, Spanish 6%, Japanese 3% |
| IMC25 by scam type | same | message | Telecom 76.5%, banking 61.8%, government 56.3%, delivery 35.3%, wrong-number 3.7%, "hey mum/dad" 11.9% |
| Indian payment SMS corpus (CC BY 4.0, synthetic) | 172 **legitimate** messages | message | **55.2% flagged** (95 of 172): card bills 6/6, failed payments 3/3, debits 41/78, credits 6/15, balance/promo messages 29/43 |
| Zenodo vishing Group B (CC BY 4.0) | 3,537 LLM-written English dialogues | transcript | Recall 98.1%, but **false-positive rate 79.7%** |
| INDICA text (licence unverified, translated TeleAntiFraud) | 300 scam + 300 legitimate per language | transcript | Legitimate call text flagged as scam: Gujarati 299/300, Hindi 299/300, Bengali 299/300, Assamese 300/300, Kannada 300/300, Malayalam 300/300. English: 122/300 flagged, scams caught 277/300 |

- **Real-report recall is the most trustworthy number here.** English scam texts are caught about 82% of the time; outside English and Hindi the message model mostly misses them (6% to 31%).
- **The call-text model cannot be used on Indic languages.** It labels essentially every Gujarati, Hindi, Bengali, Assamese, Kannada and Malayalam call text as a scam, so its scam recall there is meaningless. Odia, Tamil and Telugu were not scored because the run stopped. Trust it only for English, and even there it flagged 41% of legitimate call text.
- **Legitimate Indian payment messages are still flagged more than half the time**, consistent with every earlier measurement.
- **Change made because of this:** `risk_fusion.py` now ignores the transcript model's "scam" label when the detected language is not English and says so in the limitations (two new tests; 19 fusion tests pass). The model files are unchanged.
- The INDICA set is translated/templated and its licence is unverified; the vishing set is LLM-written. Neither says anything about real calls.

## Correction, 2026-11-01: label-level versus product-level numbers

The "flagged" and "recall" figures in the sections above count a message as caught when the model labels it *scam or spam*. The citizen-facing result is *medium* or *high* only when the model says *scam* (or a rule or another independent signal fires); a *spam* label gives *low*. At that product level the earlier numbers overstate what a user sees: for example, v1 alerted on only **33%** of real IMC25 reports (not 56% or 82%), and on **16%** of legitimate synthetic payment messages (not 55%). Use [ML_MESSAGE_V2.md](ML_MESSAGE_V2.md) for the product-level table, which also covers the v2b model and the language rules now deployed.

## What would change these numbers

Real, anonymised legitimate Indian transactional messages (to measure and then reduce the message false positives), a larger and more realistic benign URL set, and any Gujarati labelled text. Without them no improvement can be claimed honestly.
