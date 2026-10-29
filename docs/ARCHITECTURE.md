# SFIC foundation architecture

The system is organized around a provenance-preserving intelligence pipeline:

```text
Artifact -> Observation -> Entity -> RiskAssessment -> Incident -> Campaign
```

- **Artifact** is an ingested source item such as a message, URL, screenshot, email, audio file, or transaction record.
- **Observation** is an extracted, attributable fact with confidence and extractor metadata.
- **Entity** is a normalized actor or object that can be linked across artifacts.
- **RiskAssessment** records a bounded score, level, reasons, and model provenance.
- **Incident** groups evidence for an investigator-facing case.
- **Campaign** groups related incidents and entities when recurring patterns emerge.

The Phase 0 API intentionally exposes only health checks. Future features should add versioned routes without coupling the frontend to database internals.
