# Privacy: how it is enforced

## Public checks (web app, extension, Android app)

- `POST /public/check`, `/public/check-batch` and `/public/lookup` need no sign-in, store nothing and return only a verdict. The only record is an anonymous counter (event, kind, level, scam type), never text, links or numbers.
- Phone numbers and UPI IDs are never echoed back in full (`shown_as` keeps the last two digits or the bank handle).
- The extension strips query strings, fragments and credentials from addresses and skips well-known sites before anything is sent.
- The Android app keeps only level, app name, time and first reason on the phone, never message text.
- The optional LLM layer (Groq) is **off by default** and, when on, only rephrases grounded results. It is never used on private data.
- Citizen reports (`/public/report`) are sent only after an explicit consent tick. `REPORT_RETENTION_DAYS` deletes old ones when the office sets a period.

## Private SMS backups (local evaluation only)

Applies to Android "SMS Backup & Restore" XML files on the developer's own machine.

| Rule | Enforced by |
|---|---|
| Only `<sms>` is read. `<mms>` attachments and call logs are never parsed | `ml/src/private_sms.py` (`iter_messages`); call-log files are never opened |
| Outgoing messages and saved-contact conversations are dropped; ordinary-number senders are kept only when the text looks like a bank, OTP, delivery, link or payment message | `private_sms.py` |
| Duplicates across backup files are removed | SHA-256 over sender, second and text |
| Raw text exists only in memory while a message is analysed | `backend/tools/eval_private_sms.py` |
| Files that are written contain **masked** text: OTPs, phone numbers, account numbers, UPI IDs, e-mail addresses, long numbers and greeting names are replaced; links keep only the host | `mask_text` (unit-tested) |
| No network: the evaluation runs in a container started with `--network none`, URL fetching and the LLM are forced off | `docker run --network none`, env overrides in the script |
| Never trained on: the script does not train; outputs are not added to any training set | by design; see [EVALUATION.md](EVALUATION.md) |
| Never in the repository | data lives in `Resources/datasets/messages/own_phone_private/` and results in `Resources/private_eval/`, both outside the repo; `.gitignore` also blocks `*.xml` backups and `private_eval/` |

**Where the data is and how to delete it:** delete `F:\HACKHATHONS\Resources\datasets\messages\own_phone_private\` (the backups) and `F:\HACKHATHONS\Resources\private_eval\` (masked outputs and labels). Nothing else holds a copy. Masked output can still contain wording from your messages (for example a bank's template text), so treat it as private too.

**Limits of masking:** it is pattern-based. Names that do not follow "Dear/Hi/Mr" and free-form personal details can survive. Do not share the masked files.
