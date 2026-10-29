# Phase 0 smoke checks

- `GET /api/v1/health/live` returns HTTP 200 with `status=ok`.
- `GET /api/v1/health/ready` returns HTTP 200 after the service starts.
- PostgreSQL starts with the `vector` extension enabled.
- The frontend renders the SFIC foundation pipeline at `http://localhost:3000`.
