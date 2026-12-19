# REGIS

Defensive cybersecurity intelligence, multi-agent orchestration and bilingual knowledge platform.

**Status:** under construction — Phase P0 (Foundations). See `docs/architecture/` for the full specification (34 documents) and `docs/progress/LEDGER.md` for honest progress reporting.

## Quickstart (development)

```bash
make setup     # install toolchains (uv for backend, deps for frontend later)
make dev       # start dev stack (postgres+pgvector, redis) and run API locally
make test      # run test suites
make lint      # lint + type-check + import-linter
```

## Layout

- `docs/architecture/` — specification (source of truth)
- `docs/decisions/` — ADRs
- `docs/progress/LEDGER.md` — progress ledger (honest, artifact-backed)
- `backend/` — Python FastAPI backend (modular monolith)
- `frontend/` — Next.js frontend (from P5; shell in P0)
- `runtime/` — Hermes packaging (P3)
- `infra/` — compose files, Caddy, observability, backup
- `tests/` — cross-cutting test assets

## Core principles (non-negotiable)

1. Defensive only — no offensive capability exists anywhere.
2. Enforce in code, not prompts (scope, approvals, isolation).
3. Untrusted input everywhere (repos, docs, tool output, model output = data).
4. AI output is never automatically trusted.
5. Honest reporting — no fabricated results, no false completion.
