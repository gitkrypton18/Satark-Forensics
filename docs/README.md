# Project documentation: start here

Updated: 2026-10-30, Asia/Calcutta.

For Codex, Antigravity, Gemini, or another contributor continuing this project, read these documents before implementation:

1. [PROJECT_CONTEXT.md](PROJECT_CONTEXT.md): current implementation, conversation decisions, constraints, blockers, and exact next action.
2. [DELIVERY_PLAN.md](DELIVERY_PLAN.md): latest priority: finalize model artifacts tonight; integration and demonstration over Saturday/Sunday.
3. [DATA_RESOURCES.md](DATA_RESOURCES.md): actual local folders, files, schemas, counts, sources, and download limitations.
4. [ML_TRAINING.md](ML_TRAINING.md): label definitions, training/test allocation, grouped cross-validation, notebooks, pretrained components, exports, and acceptance gates.
5. [DATA_COLLECTION.md](DATA_COLLECTION.md): additional Gujarati, benign, screenshot, audio, and correlation data; synthetic-data rules.

Phase-by-phase implementation checklists: [phases/README.md](phases/README.md). Start with the status snapshot, then data audit and model finalization tonight. Phase numbers describe dependency order, not one phase per day.

Latest executed checkpoint: [ENVIRONMENT_CHECK.md](ENVIRONMENT_CHECK.md). Notebook 00 passed cell-by-cell output review and four checks; notebook 01/data splitting and classifier training are next. The user requires per-cell inspection followed by relevant unit tests for every notebook.

Current execution record: [ML_PROGRESS.md](ML_PROGRESS.md) supersedes the environment-only checkpoint. Initial audit/splits and independent benchmark/redevelopment are verified; the first URL artifact was quality-rejected, and revised URL training is live. Other classifiers remain unfinished. Read the progress record before resuming; it records exact handles, immutable data versions, tests and remaining scope.

Existing product and engineering references:

- [PRD.md](PRD.md): product scope and user journeys.
- [TRD.md](TRD.md): engineering and ML requirements.
- [ARCHITECTURE.md](ARCHITECTURE.md): pipeline and component boundaries.
- [BACKEND.md](BACKEND.md): APIs, inference workers, persistence, and model loading.
- [DATABASE_SCHEMA.md](DATABASE_SCHEMA.md): proposed schema and model provenance.
- [FRONTEND_INTEGRATION.md](FRONTEND_INTEGRATION.md): job progress, results, and evidence presentation.
- [COPILOT_AND_GRAPH.md](COPILOT_AND_GRAPH.md): link graph, investigative copilot, optional Gemini/Groq layer, dataset ingest, help bot; endpoints and key setup.
- [ML_MESSAGE_V2.md](ML_MESSAGE_V2.md): the retrained message model, the Gujarati/Hindi/English rules, the protocol that was not fully followed, and product-level results.
- [PRODUCTION_HARDENING_PLAN.md](PRODUCTION_HARDENING_PLAN.md): measured baseline, capability matrix, risks and what was done.
- [PRODUCTION_VERIFICATION.md](PRODUCTION_VERIFICATION.md): commands run, test counts, emulator results, latency and remaining blockers.
- [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md): what the product cannot do.
- [API_CONTRACTS.md](API_CONTRACTS.md): the public endpoints and their fields.
- [EXTENSION.md](EXTENSION.md): the Chrome/Edge extension (install, features, permissions, what is verified).
- [MOBILE.md](MOBILE.md): the Android app (features, build, running against your laptop, limits).
- [PRIVACY.md](PRIVACY.md): how privacy is enforced, including the local-only handling of private SMS backups.
- [SECURITY.md](SECURITY.md): controls in place and known gaps.
- [EVALUATION.md](EVALUATION.md): the offline evaluation on a real SMS inbox, results and how to repeat it.
- [PS_ALIGNMENT_AUDIT.md](PS_ALIGNMENT_AUDIT.md): how the project maps to PS000102, what was built beyond it, and what is still needed.
- [EXTERNAL_EVALUATION.md](EXTERNAL_EVALUATION.md): measured results of the saved models on newly downloaded public datasets, with caveats.
- [DATA_REQUIRED_FROM_OWNER.md](DATA_REQUIRED_FROM_OWNER.md): the real data still needed from the owner.
- [BRAND.md](BRAND.md): logo assets, brand colours, usage rules and how the vector files are rebuilt from the supplied logo pack.
- [DEPLOYMENT.md](DEPLOYMENT.md): Hostinger VPS (primary), AWS and free-tier deployment, environment variables, authentication design, backups. A living document; update it with each deployment-relevant change.

The resource manifests outside the repository record acquisition history. Documentation describes implementation status and plans; downloaded weights, proposed APIs, or scheduled work are not evidence of completed training or integration. Recheck code and manifests when resuming. No Git operations without the user's explicit authorization.

Full-product scope and remaining acceptance requirements: [PRODUCT_COMPLETION.md](PRODUCT_COMPLETION.md). Demo fixtures never replace this scope.
