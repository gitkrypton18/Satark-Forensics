# Offline evaluation on a real SMS inbox

Run on 2026-11-02 on the project owner's own phone backups (two overlapping "SMS Backup & Restore" exports). Everything ran locally with the network disabled; see [PRIVACY.md](PRIVACY.md). **These are unlabelled messages**: almost all of an inbox is legitimate, so the share of messages that raise a warning is an upper bound on the false-alarm rate, not an exact figure. Nothing here measures how many scams are missed.

## Data used

| Step | Count |
|---|---|
| SMS rows read (two files) | 6,833 |
| MMS skipped (attachments never parsed) | 676 |
| Outgoing dropped | 527 |
| Personal conversations dropped (saved contacts, or ordinary numbers with no bank/OTP/link/payment wording) | 601 |
| Duplicates across the two files | 1,672 |
| Too short | 19 |
| **Analysed** | **4,014** (3,944 from named sender IDs, 58 short codes, 12 ordinary numbers) |

Call logs were not opened.

## Result of three passes on the same messages

A warning means the citizen-facing level was *suspicious* or *high risk*.

| Measure | Pass 1: engine as it was | Pass 2: + trusted-domain list | Pass 3: + OTP rule fixes |
|---|---|---|---|
| All messages (4,014) | 26.2% | 11.5% | **10.1%** (404 warnings) |
| Messages with a link (1,464) | 62.3% | 22.1% | 21.9% |
| Messages mentioning an OTP, no link (78) | 52.6% | 52.6% | **12.8%** |
| Messages mentioning an OTP and a link (7) | 71.4% | 71.4% | 57.1% |
| Bank or payment wording (2,345) | 7.3% | 5.8% | 5.7% |
| Hindi messages (611) | 57.3% | 16.9% | 16.9% |
| English messages (1,399) | 31.2% | 18.3% | 15.9% |

What drove it:

- **The link model flagged official sites.** 819 of the pass-1 warnings came from it, mostly links to `jio.com`, `play.google.com`, `apps.apple.com`, `amazon.in`, `*.gov.in` and `*.bank.in`. JioPay sender IDs went from about 86% warned to about 4%. Fix: `backend/app/services/trusted_domains.py`, used by the risk fusion. It lists only domains whose every subdomain the owner controls (no hosting, forms, storage or shorteners) and matches on a dot boundary.
- **Genuine OTP texts looked like scams.** The "do not share" rule fired on the standard closing line of an OTP text, "enter the OTP to proceed" counted as a request, and short OTP texts without that line were not recognised as notices. Fix in `ml/src/lexicon_rules.py` with tests.

## What is still wrong

- **10% is still a lot.** In pass 3 the remaining signals are the message model (222 warnings), the link model on non-listed links such as shorteners and campaign domains (182), and the intent head (140). Some of these may be genuine promotions or spam rather than false alarms; only labels can tell.
- **OTP-with-link** texts (4 of 7) still warn, which is intended while a link is present, but cannot be judged from seven messages.
- **Scam recall is not measured here.** The inbox holds very few scams. Earlier recall figures come from public datasets (see [ML_MESSAGE_V2.md](ML_MESSAGE_V2.md) and [EXTERNAL_EVALUATION.md](EXTERNAL_EVALUATION.md)).
- The trusted-domain list is a judgement about domain ownership. It was shaped by looking at this one inbox, so the improvement is partly fitted to it and should be re-measured on another person's messages.

## Get exact numbers: label the review set

The run writes `Resources/private_eval/<run>/label.html`: all warnings (up to 250), up to 80 messages from ordinary numbers and 80 random quiet ones, with **masked text only**. Open it in a browser, mark each Scam, Legitimate or Not sure, press Save (a `labels.json` downloads), put that file next to `analysed.jsonl` and run the score step. It reports precision, recall, the false-alarm rate on legitimate messages, which signals caused the false alarms, and which sender kinds the misses came from. The review set over-samples warnings, so its rates are not inbox-wide rates.

## Repeat it

From the repository root, with the backend image built:

```bash
MSYS_NO_PATHCONV=1 docker run --rm --network none --user root --entrypoint python \
  -v "F:/HACKHATHONS/Resources:/resources:ro" \
  -v "F:/HACKHATHONS/Resources/datasets/messages/own_phone_private:/private_in:ro" \
  -v "F:/HACKHATHONS/Resources/private_eval/run:/private_out" \
  -v "F:/HACKHATHONS/Satark-Forensics/ml/src:/srv/ml/src:ro" \
  -v "F:/HACKHATHONS/Satark-Forensics/backend/app:/srv/backend/app:ro" \
  -v "F:/HACKHATHONS/Satark-Forensics/backend/tools:/srv/backend/tools:ro" \
  satark-backend tools/eval_private_sms.py run --inputs /private_in/sms-A.xml /private_in/sms-B.xml --out /private_out
```

Replace `run` with `score` (and drop `--inputs`) after saving `labels.json`. It takes about 10 minutes for 4,000 messages. A dry run is `--limit 200`. Never train on these messages; if you ever want to, collect fresh ones for testing.
