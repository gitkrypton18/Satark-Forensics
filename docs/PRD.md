# Product Requirements Document

Latest user requirement: keep detection lightweight and responsive using classical TF-IDF/logistic/linear URL models; no heavy DL fraud algorithms in default inference. Channel/scenario boundaries and model mapping: [PHISHING_SCOPE.md](PHISHING_SCOPE.md). Prioritize bank/KYC/credential/payment phishing. This does not waive failed quality checks or complete the broader application.


Continuation guide: [documentation index](README.md), [current context](PROJECT_CONTEXT.md), and [latest delivery plan](DELIVERY_PLAN.md). These distinguish implemented behaviour from product targets below.

## 1. Product summary

Satark-Forensics is a multilingual cyber-fraud detection, investigation, and threat-intelligence platform. It helps analysts convert suspicious messages, URLs, emails, screenshots, documents, and calls into explainable risk assessments and connected investigations.

## 2. Problem statement

Fraud evidence is fragmented across communication channels and file formats. Individual artifacts often appear harmless when reviewed alone, while decisive indicators are distributed across text, links, accounts, phone numbers, images, audio, and repeated infrastructure. Investigators need a single workflow that preserves source evidence, extracts indicators, explains risk, links related activity, and surfaces coordinated campaigns.

## 3. Product goals

- Reduce the time needed to triage suspicious evidence.
- Support multilingual and multimodal evidence in one investigation workflow.
- Explain why an artifact, entity, or incident is risky.
- Correlate repeated identities, infrastructure, tactics, and payment destinations.
- Help investigators discover related incidents and coordinated campaigns.
- Preserve provenance and analyst decisions for defensible case review.

## 4. Non-goals

- Automatically declaring legal guilt or criminal attribution.
- Replacing law-enforcement, compliance, or fraud-investigation judgement.
- Executing payments, blocking accounts, or contacting suspects without an authorized integration and explicit approval.
- Storing secrets or unrestricted personal data outside approved evidence and retention policies.

## 5. Primary users

### Fraud investigator

Submits evidence, reviews extracted indicators, follows entity links, manages incidents, and records a disposition.

### Threat-intelligence analyst

Searches across incidents, investigates shared infrastructure, validates clusters, and promotes confirmed relationships into campaigns.

### Investigation lead

Prioritizes high-risk work, assigns incidents, reviews analyst decisions, and monitors campaign impact.

### Platform administrator

Manages access, integrations, retention, audit requirements, and system health without receiving unnecessary access to evidence content.

## 6. Core user journeys

### 6.1 Analyse suspicious evidence

1. The investigator submits one or more artifacts.
2. The platform validates, hashes, and preserves each source.
3. Relevant text, URLs, indicators, language, and media-derived content are extracted.
4. The platform presents an explainable risk assessment with supporting observations.
5. The investigator confirms, corrects, or dismisses findings and may create an incident.

### 6.2 Investigate a connected incident

1. The investigator opens an incident and reviews its evidence timeline.
2. The platform shows linked entities and the evidence supporting each link.
3. Search and similarity results reveal related artifacts or incidents.
4. The investigator adds notes, assignments, labels, and a disposition.
5. Every material action is retained in the audit trail.

### 6.3 Detect a coordinated campaign

1. Correlation identifies shared entities, language patterns, infrastructure, or tactics across incidents.
2. The platform proposes a campaign with a confidence score and reasons.
3. An analyst validates or rejects the proposed relationships.
4. A confirmed campaign becomes a reusable intelligence object with affected incidents, entities, timeline, and indicators.

### 6.4 Use the investigative copilot

1. The investigator asks a question inside an authorized case or campaign scope.
2. The copilot retrieves relevant evidence and structured findings.
3. The response distinguishes fact, inference, and uncertainty.
4. Every factual claim links back to supporting artifacts or observations.

## 7. Functional requirements

### Evidence intake

- Accept text, URL, email, image/screenshot, document, audio/call, and structured transaction evidence.
- Capture source, timestamps, submitter, media type, file size, content hash, and optional case context.
- Reject unsupported or unsafe files with an actionable explanation.
- Detect duplicate evidence by hash while preserving submission provenance.

### Analysis

- Identify language and preserve the original text alongside translations.
- Extract text from images/documents and transcripts from audio where configured.
- Parse URLs, redirects, domains, email addresses, phones, accounts, wallets, organizations, and named persons.
- Produce confidence values and extractor/model provenance for derived observations.
- Support rule-based, reputation-based, and model-based signals without merging their provenance.

### Explainable risk

- Generate scores on a documented bounded scale and map them to low, medium, high, or critical levels.
- Present human-readable reasons and supporting evidence.
- Version assessments when inputs, rules, or models change.
- Allow authorized analyst review and override without deleting the original assessment.

### Investigation and correlation

- Create incidents from selected evidence and entities.
- Support status, priority, assignment, notes, labels, and dispositions.
- Search and filter across artifacts, indicators, entities, incidents, and campaigns.
- Surface related records using exact matches, graph links, temporal patterns, and vector similarity.
- Require analyst confirmation before a proposed campaign is treated as confirmed.

### Copilot

- Answer only from evidence the current user is authorized to access.
- Cite supporting records and show uncertainty.
- Refuse unsupported conclusions and avoid inventing evidence.
- Support summaries, timelines, related-evidence discovery, and suggested next investigative steps.

### Governance

- Record authentication, evidence access, downloads, exports, edits, overrides, and administrative actions.
- Support configurable retention and deletion workflows.
- Protect sensitive fields in logs and error messages.

## 8. Success measures

- Median time from submission to first usable assessment.
- Percentage of assessment reasons that resolve to accessible supporting evidence.
- Investigator acceptance/correction rate for extracted indicators.
- Precision of analyst-confirmed incident and campaign correlations.
- Reduction in time spent finding related evidence.
- Number of unauthorized-access or provenance-loss incidents, targeted at zero.

## 9. Release acceptance criteria

- A user can submit supported evidence and receive a traceable analysis result.
- An assessment contains a score, level, reasons, provenance, and evidence references.
- Related evidence can be grouped into an incident and reviewed as a timeline.
- Entity links display the observations that created them.
- Campaign suggestions remain proposals until analyst confirmation.
- Copilot responses cite authorized sources and expose uncertainty.
- Critical workflows are covered by automated tests and auditable events.

## 10. ML scope and evidence for the current delivery

Immediate classifier work covers URLs, messages, emails, and call transcripts. Screenshot OCR feeds text/URL detection; audio requires a separately available speech recognizer. Keep benign, general spam, and scam categories distinct. Documents and transaction artifacts remain product scope but have no dedicated training dataset identified in the current resource pack.

The user targets model finalization tonight (Friday 2026-10-30), with Saturday/Sunday focused on integration and demonstration. This deadline does not establish production accuracy or completed access to gated models. Per-language/category/source results, independent holdouts, legitimate-lookalike false alarms, and media extraction errors must accompany claims. Additional Gujarati/media/correlation collections are proposed in [DATA_COLLECTION.md](DATA_COLLECTION.md); invented examples remain labelled fictional/synthetic.
