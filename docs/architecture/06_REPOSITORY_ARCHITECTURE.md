# 06 — Repository Architecture

**Status:** DRAFT v0.1. **Depends on:** 03 (modules/dependency rules), 05, 08, 17, 23. Monorepo with strict boundaries. Names are normative; the coding agent may add files but must not move responsibilities between directories without an ADR.

## 1. Top-level layout
```
regis/
├─ README.md                       # orientation, quickstart, links to docs/
├─ AGENTS.md / CONTRIBUTING.md     # rules for coding agents & humans (generated from doc 30)
├─ Makefile / justfile             # canonical commands: setup, dev, test, lint, migrate, up, down
├─ docs/                           # architecture package (this documentation set), ADRs, runbooks
│  ├─ architecture/                # copies of docs 00–30 (source of truth for the build)
│  ├─ decisions/                   # ADR-0001-hermes-pin.md, ADR-0002-version-pins.md, …
│  ├─ providers/                   # verified provider API notes with links (VP-01..)
│  ├─ runbooks/                    # RB-01..RB-19+
│  └─ progress/LEDGER.md           # coding-agent progress ledger (doc 30)
├─ backend/
├─ frontend/
├─ runtime/                        # Hermes packaging & profiles
├─ skills/                         # first-party skill packages (regis.core.*)
├─ schemas/                        # shared JSON Schemas (agent I/O, events, skills)
├─ infra/                          # compose, Caddy, observability, backup, host hardening
├─ tests/                          # cross-cutting: e2e, perf, eval datasets, security corpora
├─ scripts/                        # dev/ops scripts (idempotent, documented)
├─ reports/                        # generated test/eval reports (gitignored except templates)
└─ .github/ (or CI config)         # pipelines
```

## 2. `backend/`
```
backend/
├─ pyproject.toml, uv/pip lock with hashes
├─ alembic/                        # migrations (versions/, env.py); migrator role only
├─ regis/
│  ├─ main.py                      # app factory, middleware wiring
│  ├─ config/                      # typed settings, profiles
│  ├─ core/                        # cross-cutting kernel: ids (UUIDv7), time, errors, context (ProjectContext), redaction, logging, tracing, pagination, idempotency, security headers
│  ├─ db/                          # engine/session, base models, unit-of-work, RLS helpers
│  ├─ modules/
│  │  ├─ iam/ projects/ agents/ providers/ gateway/ runtime/ orchestration/
│  │  ├─ approvals/ security_intel/ findings/ knowledge/ retrieval/ memory/
│  │  ├─ skills/ mcp_server/ diagnostics/ reporting/ usage/ events/ audit/ notifications/
│  │  └─ <module>/
│  │      ├─ api.py                # (optional) router factory: thin
│  │      ├─ schemas.py            # Pydantic DTOs (public)
│  │      ├─ service.py            # public interface used by other modules
│  │      ├─ models.py             # SQLAlchemy models (private)
│  │      ├─ repo.py               # DB access (private)
│  │      ├─ events.py             # domain events emitted/consumed
│  │      ├─ policies.py           # authz rules for this module
│  │      └─ tests/ (unit)
│  ├─ gateway/adapters/            # openai/, anthropic/, gemini/, openai_compatible/ (+ contract tests)
│  ├─ runtime/adapters/hermes/     # HermesAdapter (HTTP/SSE), mapping, conformance check
│  ├─ analyzers/                   # analyzer plug-ins implementing the Observation contract
│  ├─ api/                         # versioned routers aggregation: v1/, ws/, internal/ (gateway facade, mcp)
│  └─ workers/                     # entrypoints: execution_worker, scheduler(reaper+relay), ingestion_worker, report_worker, toolrunner
└─ tests/                          # integration, contract, orchestration, migration, security
```
**Dependency rules (enforced by import-linter config in `backend/importlinter.ini`):**
1. `core` imports nothing from `modules`. `modules/*` may import `core` and `db`.
2. Module→module imports only the other module's `service`/`schemas`/`events` (never `models`/`repo`), and only in directions allowed by doc 03 §3.
3. `api/` and `workers/` import module services; modules never import `api/` or `workers/`.
4. Provider SDKs are importable only under `gateway/adapters/*`.
5. Raw SQL only in `repo.py` files; `text()` usage requires a `# sql-reviewed:` marker (lint).
6. No `modules/*/models` imports in `alembic` except via the central model registry in `db/`.
7. `modules/mcp_server` is the only place exposing agent-callable tools, and every tool passes through the enforcement chain (doc 17 §6).

## 3. `frontend/`
```
frontend/
├─ package.json, lockfile
├─ src/
│  ├─ app/                         # Next.js routes per doc 21 §3 (route groups: (auth), (app))
│  ├─ components/                  # ui/ (design-system primitives), domain/ (finding, approval, graph…)
│  ├─ features/                    # feature modules: dashboard, projects, runs, agents, models, skills, dictionary, knowledge, findings, approvals, memory, debug, reports, analytics, audit, admin
│  ├─ realtime/                    # RealtimeClient, reducers, replay logic (doc 22)
│  ├─ lib/                         # api client (generated from OpenAPI), auth, i18n, formatters, bidi utils
│  ├─ stores/                      # Zustand stores
│  ├─ styles/                      # tokens.css, themes (cyber, high-readability), fonts (local)
│  └─ i18n/                        # en.json, fa.json (ICU)
├─ tests/ (component, a11y, e2e specs)
└─ eslint/tsconfig strict
```
Rules: features don't import each other's internals (use `components/domain` or public feature index); API types are generated into `lib/api/generated` (never hand-edited); no secrets in the frontend env.

## 4. `runtime/`
```
runtime/
├─ hermes/
│  ├─ Dockerfile                   # pinned Hermes version/commit; installs from verified artifact (no curl|bash at runtime)
│  ├─ profiles/                    # pc-read-knowledge/, pc-read-project/, pc-propose/ (config templates; no secrets)
│  ├─ conformance/                 # expected toolsets/skills manifests, conformance script
│  └─ README.md                    # pin record, upgrade procedure
└─ toolrunner/                     # sandbox image for skills/analyzers
```

## 5. `skills/`
`skills/regis.core.repo/`, `regis.core.knowledge/`, `regis.core.findings/`, … each with `skill.yaml`, `src/`, `schemas/`, `tests/`, `GUIDANCE.md` (doc 17 §2). A CI job validates all first-party skills through the same pipeline as third-party skills.

## 6. `schemas/`
`schemas/agents/*.json` (I/O schemas per agent template), `schemas/events/*.json` (event data schemas, versioned), `schemas/skills/skill.schema.json`, `schemas/reports/*.json`. Backend and frontend generate/validate against these; CI checks consistency with OpenAPI.

## 7. `infra/`
```
infra/
├─ compose/ (dev.yml, prod.yml, scale-notes.md)
├─ caddy/Caddyfile
├─ postgres/ (init.sql roles, postgresql.conf template, extensions)
├─ redis/redis.conf
├─ observability/ (prometheus rules, alert rules, grafana dashboards JSON, otel config)
├─ backup/ (scripts, cron, restore runbook scripts)
├─ host/ (hardening checklist scripts, firewall rules)
└─ secrets/README.md               # how secrets are provisioned (never committed)
```

## 8. `tests/` (top-level)
`e2e/`, `perf/`, `eval/datasets/` + `eval/harness/`, `security/corpora/` (prompt-injection corpus, SSRF cases, hostile files — **inert text/data only**), `REGISTRY.md` (test ids ↔ requirements ↔ docs).

## 9. Conventions
- **Branching/PRs:** trunk-based with short branches; PR template requires: linked requirement ids, tests added, docs updated, security checklist, migration notes.
- **Commits:** conventional commits; ADRs for decisions that alter docs.
- **Code quality:** formatters/linters (ruff/black-class, mypy/pyright strict on `core`, `orchestration`, `iam`, `approvals`, `gateway`; ESLint+TS strict), pre-commit hooks, CI gates (doc 25 §7).
- **Naming:** DB `snake_case`, API JSON `camelCase`, events `dot.case`, tool ids `skill.tool`, module names as in doc 03, UUIDv7 everywhere.
- **Feature placement guide:** new domain behavior → its module's `service.py`; new endpoint → module `api.py` + registered in `api/v1`; new agent-callable capability → a skill under `skills/` (never an ad-hoc MCP function); new provider → `gateway/adapters/<name>/` + contract tests; new analyzer → `analyzers/`; new UI screen → `frontend/src/features/<x>` + route in `app/`; new event → `schemas/events` + module `events.py` + catalog entry in doc 11/22.
- **Documentation updates:** any change to behavior described in docs requires updating the relevant doc in the same PR; `docs/progress/LEDGER.md` updated at the end of each work session.
