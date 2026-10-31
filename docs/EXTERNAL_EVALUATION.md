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

## What would change these numbers

Real, anonymised legitimate Indian transactional messages (to measure and then reduce the message false positives), a larger and more realistic benign URL set, and any Gujarati labelled text. Without them no improvement can be claimed honestly.
