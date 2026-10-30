# Lightweight phishing scope and model mapping

Updated 2026-10-31 following the user's instruction: basic models, low latency, responsive application, no heavy deep-learning fraud algorithms. This narrows implementation priorities without pretending unfinished quality checks passed. The full investigation product remains in PRD.md and PRODUCT_COMPLETION.md; the present ML delivery is the reusable detection layer.

## Problem in plain language

Suspicious links, SMS/WhatsApp messages, emails, screenshots/documents and calls arrive in different formats. The system should extract their readable content and indicators, flag phishing or social-engineering risk, retain evidence/model provenance and let an investigator review uncertain findings. It must distinguish ordinary messages and general advertising from attempted credential theft or deceptive payment requests.

## Primary phishing scenarios

Prioritize bank/KYC/account-freeze impersonation, OTP/password/card-secret theft, and UPI/payment/refund deception. These are scenarios within shared classifiers, not separate models for every scam name. Courier, job, loan, prize, electricity and e-Challan patterns remain secondary source-labelled intent suggestions. Digital-arrest/police impersonation is relevant transcript/social-engineering content, but is not a separately validated fine-grained message class. Current labels do not establish validated coverage of every scenario.

## Channels and basic algorithms

- URL phishing: the selected scheme-neutral character/word hashing model with SGD logistic loss. It reads URL strings; it does not inspect a live webpage or prove that a page is safe.
- SMS/WhatsApp-style smishing: word/character TF-IDF with logistic regression, classifying benign/general spam/scam. One additional lightweight twelve-way logistic classifier suggests the existing intent labels; five small logistic heads suggest social-engineering flags. No separate model per category.
- Email: word TF-IDF with logistic regression and separate URL evidence. Current target is ham versus unwanted spam/phishing mixture; do not advertise a pure phishing diagnosis without phishing-specific validation.
- Vishing/call transcripts: word TF-IDF with logistic regression on transcript text. Its small source corpus makes this provisional. Raw audio transcription is optional preprocessing and must stay outside the default fast classifier path.
- Screenshot/PDF text: existing local OCR/native PDF extraction, then the same message and URL classifiers. There is no separate image/document fraud network. QR-code decoding is not implemented and must not be claimed complete.
- Supporting evidence: checksum-verified offline feed lookup, source-offset indicator extraction and optional small fastText language identification. These are distinct from fraud classifier scores.

## Speed and deployment rules

Load trusted models once per worker; reuse feature transforms and classifier scores within each request. Do not train or reload all models for each API request. Use asynchronous processing for OCR/PDF/audio work when the backend is integrated. Measure cold initialization and warm per-request latency separately, including full message heads, rather than claiming a GPU or a pretrained download makes the product fast.

E5/BERT/IndicConformer/IndicTrans2 and heavy neural fraud models are not part of default inference. Previously downloaded pretrained resources remain preserved for provenance/optional research; they are not required to run the basic classifiers. A worker may separately opt into speech transcription, with its own latency and dependency limits. Similarity can later use shared indicators plus TF-IDF/cosine as a lightweight alternative; it must not confirm a campaign by itself.

## Quality limits stay visible

English/Hindi/Hinglish are the existing communication-data focus. Gujarati language ID/OCR work, but natural Gujarati fraud accuracy is not independently validated; synthetic Gujarati contrasts are development data only. Source-label conflicts, legitimate-lookalike false alarms and synthetic/call-source limitations remain acceptance gaps. A failed development gate remains failed even if the product scope or latency priority changes.
