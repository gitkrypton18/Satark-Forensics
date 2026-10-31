# Data the project owner must supply

Last updated 2026-10-31. These gaps cannot be closed honestly with public downloads or synthetic data, and the
validation claims below stay **unmade** until the data exists. Nothing here was invented to fill a gap.

## What public data was added, and what it is (and is not) good for

| Dataset | Licence | Role | Not suitable for |
|---|---|---|---|
| Mendeley "1000 Images of Malicious and Benign QR codes 2025" (`Resources/datasets/qr/mendeley_malicious_benign_qr_1000`) | CC BY 4.0 | External test of QR decoding and of the URL model on decoded URLs | Training; claims about QR codes in photos or PDFs (all images are clean 330 px renders); a representative benign class (benign URLs are top-ranked domains) |
| pirocheto/phishing-url (`Resources/datasets/url/external_test/pirocheto_phishing_url`) | CC BY 4.0 | External test of the URL model | Training; real-world false-positive claims (benign set is article pages) |
| ealvaradob/phishing-dataset, texts.json (`Resources/datasets/messages/ealvaradob_phishing_texts`) | Apache-2.0 | Contaminated sanity check only | Any independent accuracy claim: it is compiled from sources we already train on |
| phishing_pot sample, 300 emails (`Resources/datasets/emails/phishing_pot_sample`) | **CC BY-NC 4.0, non-commercial only** | Unlabelled behaviour check of the header parser | Training or accuracy claims (no labels); any commercial use; committing to Git or republishing (real third-party addresses) |

**Confirmed 2026-10-31 by the project owner: strictly non-commercial.** The sample may be used for local, test-only purposes.
If that ever changes, delete `Resources/datasets/emails/phishing_pot_sample`. Never commit or republish it.
Each dataset folder has a `PROVENANCE.json`; a rejected candidate is recorded in
`Resources/manifests/rejected_datasets.json`.

QR external evaluation of the saved URL model on all 1,000 decoded URLs: recall 82.0%, benign false-positive rate
12.2%, precision 87.0% (410 TP, 61 FP, 90 FN, 439 TN). Restricted to the 799 domains absent from the URL training
corpus: recall 81.6%, benign FPR 13.2%. Report: `Resources/experiments/qr_external_eval_20261031/report.json`.
A 12-13% false-positive rate on benign links is high and is a measured limitation, not a pass.

## What only you can provide

1. **Real legitimate Indian transactional messages, anonymised** (bank alerts, OTP, delivery, government,
   utility, telecom). Today only 7 benign OTP and 1 OTP+bank rows exist in validation; benign messages that mention
   bank/account/UPI are flagged non-benign 37.7% of the time (n=61). Without this data the OTP handling cannot be
   relaxed and the false-positive rate cannot be measured honestly. Replace names, numbers, account digits and
   links; keep sender-ID style, wording, language and script. A few hundred is useful, a few thousand is good.
2. **Natural Gujarati scam and legitimate messages.** The message corpus contains zero Gujarati rows. Gujarati
   stays labelled *unvalidated* in the product until real, labelled text is validated on a held-out set.
3. **Consented Indian scam-call audio or transcripts.** Without it, the audio path is generic ASR plus a text
   classifier with no domain validation.
4. **Real labelled emails you may legally use**, if email classification is to be claimed. Header analysis needs
   no labels; classification does.
5. **A decision on live URL checks.** `URL_CHECKS_ENABLED` is off by default. Turn it on only if the server may
   contact link hosts.

## Rules that apply to anything you add

- Put it under `Resources/datasets/<area>/<name>/` with a `PROVENANCE.json` (source, licence, date, SHA-256,
  rows, label counts, languages, intended use, split role, restrictions). Existing folders are never reorganised.
- Data used in testing is never used in training or threshold tuning.
- Synthetic examples may be used for development and debugging only; they are never counted as validation.

Results of the external evaluations, and why some of them are not independent: [EXTERNAL_EVALUATION.md](EXTERNAL_EVALUATION.md). One more option for you: the IEEE DataPort "Spam SMS in Hindi Language" set (3,894 labelled messages) needs a login, so it was not downloaded; if its terms suit a non-commercial project you can download it yourself into `Resources/datasets/messages/`.
