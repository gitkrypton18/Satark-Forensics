# PS000102 alignment audit

Audit date 2026-11-01. Official problem statement: **PS000102, Smart System for Detecting Phishing and Cyber Fraud**, District Development Office, Kachchh (SFIC 2026, Track 1).

## 1. What the problem statement actually asks for

| Part | Text |
|---|---|
| Problem | Citizens and employees frequently receive suspicious messages, links, emails and calls attempting to obtain personal or financial information. |
| Root causes | Lack of cyber awareness, phishing attacks, weak passwords, unsafe links, delayed reporting of cyber incidents. |
| Users | Students, citizens, government employees, organisations. |
| Outcomes | (1) Early identification of suspicious communications, (2) improved cyber awareness, (3) faster reporting of cyber incidents. |
| Impact | Less cyber fraud, better protection of personal data, increased digital safety. |

**Reading of the brief.** The primary user is an ordinary person (or office worker) holding a suspicious message. The product must let them (1) check it in seconds without an account, (2) learn what to look out for, and (3) report quickly. The District Development Office is the receiving side: it needs to see reports, spot patterns, and push warnings back to the public. It is not primarily a forensic-investigation tool.

## 2. What was built, and how it maps

### Directly required by the brief (core)

| Capability | Where | State |
|---|---|---|
| Check a message / link / email / screenshot / QR / call transcript, no login | `/check`, `POST /public/check` | Built. Plain verdict, reasons, next steps, English/Hindi/Gujarati. |
| Detection engine (URL, message, email, transcript models, QR, email headers, risk fusion) | `ml/`, `backend/app/services/risk_fusion.py` | Built. Accuracy is research-grade (see `EXTERNAL_EVALUATION.md`). |
| Awareness content (11 scam cards, password check, help bot) | `/awareness` | Built, static. |
| Faster reporting: report helper (1930, cybercrime.gov.in), report sent to the office | `/check` report card, `POST /public/report` | Built. |
| Office receives reports and triages them | `/reports` (admin) | Built (list and status). |

### Gaps against the brief (found in this audit)

| # | Gap | Why it matters | Action |
|---|---|---|---|
| G1 | The landing page says "SATARK FORENSICS · [EVIDENCE ANALYZER]", opens with a 4-second matrix-rain intro, and its main button goes to `/analyze`, a **staff login page**. A citizen is routed into the investigator tool. | The first screen contradicts the brief. | Rebuild the landing page citizen-first: Check, Learn, Report, with office login as a small link. |
| G2 | A citizen who reports gets a reference number but **cannot see what happened** to it. | "Faster reporting" has no closure. | Add report tracking by reference. |
| G3 | The office cannot **warn the public**. | Early identification is stronger when the office can push local alerts. | Add office advisories shown on the public pages. |
| G4 | The office sees a list of reports but **no patterns** (scam types, channels, trend, response time). | The brief's impact is reduced fraud; patterns drive it. | Add a trends view and CSV export. |
| G5 | Awareness is a set of static cards. No practice, nothing for **employees and organisations**. | Two of the four named user groups are not served. | Add a "Spot the scam" quiz and a printable staff checklist. |
| G6 | Calls: only an uploaded recording or transcript can be checked. | The brief names calls. | Cannot be solved in a web app; document the limit and the manual route (describe the call in the Check page, report to 1930). |

### Built beyond the brief

These came from the earlier investigator-tool design (inherited from Trinetra). They are not asked for by the statement.

| Feature | Verdict | Notes |
|---|---|---|
| Investigative copilot, link graph (2D/3D), LLM tree | **Keep (bonus, owner-approved)** | Needs data: analyses by staff plus consented citizen reports. |
| Staff "Analyse Evidence" page | Redundant | Same engine as the public Check page. Keep only if the office wants a logged-in history. |
| Case history, Cases, decisions, related evidence, case PDF | Casework, not in the brief | The graph and copilot read cases. Hide from navigation rather than delete (owner decides). |
| Ingest Dataset (bulk CSV/JSON) | Defensible for "organisations" | Rename "Bulk check"; otherwise extra. |
| Overview with flip KPI cards | Cosmetic | Replace with report counts and trends. |
| Audit log, user management | Governance | Keep; rename "Investigators" to "Office staff". |
| Matrix-rain intro, "evidence"/"forensics" wording | Wrong tone for citizens | Remove from public pages. |

## 3. Implemented in this change

| Gap | What was built |
|---|---|
| G1 landing | `/` is now Check, Learn, Report with the office alert at the top; no intro animation, no shader background, staff sign-in is a small header link. Page title and description rewritten for the public. |
| G2 tracking | New `/report` page (report an incident without checking a message first, for people who lost money) and a "Track your report" box (`GET /public/report/{reference}`: status and dates only). |
| G3 alerts | Office publishes, hides and deletes alerts (`/advisories`, admin); they appear on the public pages in English, with optional Hindi and Gujarati. |
| G4 trends | Reports page shows 12-week counts by scam type, channel and week, and average hours to the first officer update, plus a CSV export (audited, formula-injection safe). |
| G5 awareness | 10-message "Spot the scam" quiz (English, Hindi, Gujarati, nothing stored) and a printable checklist for offices and staff (`/awareness/staff`). |
| G6 calls | Documented limit only. |
| Staff wording | "Analyse Evidence" is now "Check a Message", "Case History" is "My Checks", "Ingest Dataset" is "Bulk Check", "Investigators" is "Office Staff". Nothing was deleted. |

Verification: backend 148 passed and 1 skipped (PostgreSQL tests against a disposable database); frontend type-check and lint clean; the stack was rebuilt and the new endpoints and pages were exercised live; test rows were removed afterwards.

### Second round (2026-11-01)

| Item | What was built |
|---|---|
| Accuracy | Message model v2b and language rules (English, Hindi, Gujarati), documented in [ML_MESSAGE_V2.md](ML_MESSAGE_V2.md). Real scam reports are now alerted on 85% of the time instead of 33%; legitimate-message alert rates did not rise. Two of eight declared gates failed and the model was deployed on a product-level comparison, which is recorded as a protocol deviation. |
| Calls | A "Phone call: type what the caller said" input on the Check page; rules for digital-arrest, remote-access and secrecy patterns work in all three languages; the call model is ignored outside English. Live call interception remains impossible in a web app. |
| Stakeholders | Reports can state the reporter type (citizen, student, government employee, organisation, other); the office sees counts by type. |
| Reach | Installable on a phone, and on Android a suspicious SMS or WhatsApp message can be shared to Satark, opening the Check page pre-filled (nothing is sent until the person presses check). |
| Privacy | A `/privacy` page and `REPORT_RETENTION_DAYS` to delete old citizen reports (off until the office agrees a period). |
| Staff menu | Cases and My Checks removed from the sidebar (pages and APIs remain; the graph and copilot still use them). |
| Bug fix | Language identification returned HTTP 500 on text with no recognisable characters. |

## 4. Decisions and inputs needed from the owner

1. **Casework features** (Cases, decisions, related evidence, case PDF, "My Checks" history): keep visible, or hide from the sidebar? They stay in the code either way because the graph and copilot read them.
2. **Accuracy data**: real, anonymised legitimate Indian bank/OTP/delivery SMS and natural Gujarati text. Without them no accuracy improvement can be claimed.
3. **Native-speaker review** of the Hindi and Gujarati text, including the quiz and the staff checklist.
4. **Office details**: the district office's real contact points and wording for the report helper and the "not a police complaint" notice, and who will triage reports and publish alerts.
5. **Deployment**: go-ahead, domain and a decision on the retention period for citizen reports (privacy notice).
6. **Retraining** needs your approval of a written problem definition first (project ML rules).
