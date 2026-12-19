# 10 — Multi-Model Provider Architecture

**Status:** DRAFT v0.1. **Depends on:** 03, 04 (F8), 07 §4, 11. **Verification debt:** provider API details (request/response fields, error codes, structured-output and refusal signalling, rate-limit headers) are **not yet verified** against current official docs; every adapter must start with a documented verification task (VP-01…VP-04 below). Nothing here asserts a specific provider field name.

## 1. Goals
One internal contract for all model access; no module except `gateway.adapters.*` imports a provider SDK; every model call (including those made by Hermes) passes through the **REGIS LLM Gateway** so that credentials, policy, usage, refusal handling and fallback rules are centralized.

## 2. Components
| Component | Responsibility |
|---|---|
| **Provider registry** | `model_provider` rows + adapter class bound by `kind`. |
| **Model registry** | `model` rows: capabilities, context window, max output, prices (estimates), status. |
| **Credential service** | Envelope-encrypted secrets; decrypts only inside the Gateway process; never logged; rotation and revocation. |
| **Adapters** | One per provider family: `openai`, `anthropic`, `gemini`, `openai_compatible`. Translate normalized request ⇄ provider wire format. |
| **Gateway core** | AuthN of callers (workers, Hermes via per-attempt token), policy checks, rate limiting, timeouts, retries, streaming proxy, usage/cost recording, refusal capture, audit. |
| **Facade** | OpenAI-compatible HTTP endpoint (`/gateway/v1/chat/completions`) used by Hermes as `base_url`; internal Python API for REGIS-native callers (planner, verifier, report generator). |
| **Health monitor** | Active low-cost probes + passive error-rate tracking → `model_provider.health`. |

## 3. Normalized contracts (Pydantic-style)
```python
class LLMRequest:
    request_id: UUID; org_id; project_id; task_run_id; attempt_id | None
    model_id: UUID                    # resolved from agent_version; NOT chosen by the caller at runtime
    messages: list[Message]           # role, content parts (text/image), tool_calls, tool_results
    tools: list[ToolSpec] | None
    response_format: ResponseFormat | None   # text | json_schema(schema)
    params: Sampling                  # temperature, top_p, max_output_tokens, stop, seed?
    timeout_s: int; stream: bool
    provenance: dict                  # tags marking untrusted segments (doc 20)

class LLMResponse:
    request_id; provider_id; model_key_served: str
    content: list[Part]; tool_calls: list[ToolCall]
    finish_reason: Literal["stop","length","tool_calls","content_filter","refusal","error"]
    usage: Usage(input, output, cached, reasoning?)
    raw_ref: str | None               # reference to redacted raw payload (debug retention policy)
    refusal: RefusalInfo | None       # populated when the provider declines

class LLMError:  # normalized taxonomy
    kind: Literal["auth","permission","rate_limited","quota_exhausted","timeout","connection",
                  "provider_5xx","bad_request","context_overflow","invalid_structured_output",
                  "content_filtered","refusal","cancelled","unknown"]
    retryable: bool; retry_after_s: float | None; provider_code: str | None; message_redacted: str
```
Adapters must map every provider error into `LLMError`; unmapped errors become `unknown` (never silently swallowed) and raise a diagnostics event.

## 4. Capabilities and selection
- Capability flags per model: `tools`, `vision`, `json_schema`, `streaming`, `reasoning`, `max_context`, `max_output`. A node cannot be scheduled on a model lacking required capabilities (validated at agent-version approval **and** at claim time).
- **Model assignment is an agent-version property** (07 `agent_version.model_id`). The Gateway rejects a caller-supplied model that differs from the attempt's assigned model unless a human-approved override exists (prevents a compromised runtime from selecting arbitrary models).
- **Context accounting:** Gateway counts/estimates input tokens before sending; if `input + max_output > context_window` it returns `context_overflow` (typed) rather than letting the provider truncate silently. Context-management strategy (summarize/truncate/retrieve) belongs to the agent `context_policy`, not the Gateway.

## 5. Reliability policy
| Concern | Policy |
|---|---|
| Timeouts | Per request (connect / first-token / total) from agent limits; defaults from model metadata. |
| Retries | Only for `rate_limited`, `timeout`, `connection`, `provider_5xx`; exponential backoff + jitter; honor `retry_after`; max attempts from policy (default 3); **same provider, same model, same request**. Never retry `refusal`, `content_filtered`, `bad_request`, `auth`. |
| Rate limits | Token-bucket per (provider credential, model) in Redis (RPM, TPM), counters mirrored in PG for audit; callers wait in a bounded queue or receive `rate_limited` with ETA; global backpressure shown in UI. |
| Idempotency | Gateway request id logged; retries of a *streamed* response after partial output are not transparently resumed — surfaced as `interrupted` to the node. |
| Streaming | Normalized SSE chunks (`delta`, `tool_call_delta`, `usage`, `done`); Gateway buffers for usage accounting and refusal detection. |
| Structured output | If model supports `json_schema` use native mode; else instruction + parse. Validate with the declared schema either way. One *logged* repair attempt is allowed by the orchestrator (doc 11 §7), never by the Gateway silently. |
| Circuit breaker | Per provider+model: open after N consecutive/ratio failures; open state makes new requests fail fast with `provider_unavailable`; half-open probes. **Opening a breaker does not trigger fallback by itself** (see §6). |

## 6. Fallback, refusal, and the "no circumvention" rule

**Fallback is a policy, not a reflex.** `agent_version.fallback_policy` is empty by default. A fallback model may be listed only for *infrastructure* failure kinds (`provider_5xx`, `timeout`, `connection`, `rate_limited` beyond max wait, `quota_exhausted`, circuit open). A fallback is never permitted for `refusal`, `content_filtered`, or `bad_request`.

Fallback rules when permitted:
1. The fallback model must satisfy the node's required capabilities and data-handling classification (project may forbid certain providers for certain data).
2. The **request is byte-identical in intent**: same messages/tools/schema; only wire-format translation changes. No rewriting, softening, disguising, or re-framing.
3. The switch is recorded (`model.fallback_used` event, `served_provider/served_model` on the attempt) and visible in UI and reports.
4. Hermes' own fallback is disabled (doc 04 F8); the adapter flags any `runtime.requested ≠ runtime.served` as `policy_violation`.

**Refusal handling flow**
```mermaid
sequenceDiagram
  participant H as Hermes/Caller
  participant G as Gateway
  participant P as Provider
  participant O as Orchestrator
  participant U as Human
  H->>G: LLMRequest
  G->>P: translated request
  P-->>G: refusal / content filter signal
  G->>G: classify as refusal, persist model.refusal event with original request ref
  G-->>H: LLMResponse(finish_reason=refusal, refusal.info)
  H-->>O: attempt ends with ModelRefusal
  O->>O: node -> waiting_human_input (no automatic retry, no model switch)
  O-->>U: notification: what was refused, which model, why (as reported), original context
  U->>O: choose: (a) edit task within policy, (b) explicitly approve running on another model, (c) abandon
```
- The explanation shown to users contains only what the provider reported plus REGIS's own limitation note; REGIS does not speculate about or help engineer around the provider's reasons.
- Option (b) creates an `ApprovalRequest(kind=model_override)` bound to the exact request hash; the human is told the request is unchanged. A different provider's own policy applies to it.
- Safe alternative offering: the UI proposes narrower defensive framings **to the human as suggestions they may edit**; REGIS never applies them automatically.
- **Detection:** refusal signalling differs per provider (explicit field, finish reason, or in-band text). Adapters implement `detect_refusal()`; an in-band-text heuristic is marked `confidence: low` and shown as "possible refusal" for human review instead of auto-classifying.

## 7. Hybrid multi-model workflows
Patterns expressed as plan nodes (doc 11), each node with its own agent version/model:
- **Plan → Analyze → Review → Report** (four models or fewer).
- **Independent verification:** verifier node must use a different model/provider than the producer when `independent_model=true`; the verifier receives claims + evidence, not the producer's chain of thought.
- **Model comparison:** `compare` plan fan-out runs the same *unchanged* node input on N models; results stored side-by-side with usage, latency, schema-validity, and (optionally) a reviewer score; the UI shows diffs. Cost is pre-estimated and requires approval above a project threshold.
- **Preservation of intent/security context:** every node carries `task_intent_ref`, `scope_id`, and data classification; the Gateway rejects requests lacking them; the context is injected by REGIS, not trusted from model output.

## 8. Usage and cost
- Record per call: tokens in/out/cached, model, provider, latency, status, cost estimate = tokens × model price metadata (labelled **estimate**; `price_as_of` displayed). Reconcile with provider-reported usage where available.
- Budgets enforced pre-call (reservation) and post-call (reconciliation); exceeding → typed `budget_exhausted` (doc 11 §6).
- Dashboards: cost per project/agent/model/day, tokens per task, refusal rate, fallback rate, p50/p95 latency, error kinds.

## 9. Security of the Gateway
- Callers authenticate with **per-attempt tokens** (short-lived, scoped to attempt/project/model); Hermes receives that token as its "API key" for `base_url`. Revocation on cancel/finish makes further calls fail.
- Provider secrets exist only in Gateway memory; separate container/process from workers if feasible; strict egress allowlist = provider hostnames only.
- Prompt/response bodies are not logged by default; debug capture is opt-in per project, redacted, time-limited, and access-controlled.
- Data-residency/data-classification flags per provider/model; projects can allowlist providers.
- Response content from models is **untrusted**: Gateway never executes it; tool calls returned by models are validated against the attempt's allowed tools before being forwarded.

## 10. Provider adapter test requirements
Each adapter ships a **contract test suite** run against (a) a recorded/stub server and (b) optional live smoke tests (gated, real keys supplied by the operator): normal completion, streaming, tool call, structured output valid/invalid, context overflow, auth failure, rate-limit with retry-after, 5xx, timeout, refusal/content-filter, cancellation mid-stream, usage accounting. Tests assert normalization into `LLMError`/`finish_reason`, **no automatic cross-provider retry on refusal**, and secret redaction in logs.

## 11. Verification tasks
| ID | Verify |
|---|---|
| VP-01 | Current official API shapes, streaming formats, tool-calling formats, error codes for OpenAI, Anthropic, Gemini; document with links in `docs/providers/*.md`. |
| VP-02 | How each provider signals refusals/content filtering and what metadata is available. |
| VP-03 | Token-count/usage fields and caching semantics per provider (for cost estimation). |
| VP-04 | Hermes behavior when `base_url` points at the Gateway (tool calls, streaming, reasoning fields) — doc 04 V-07/V-08. |

## 12. Acceptance criteria (excerpt)
- Replacing a provider SDK version touches only `gateway/adapters/<provider>/`.
- A simulated refusal never results in a request to a second provider without a recorded human approval.
- Hermes cannot use a model other than the attempt's assigned one (test with a forged model name).
- Revoking an attempt token causes the next Gateway call to fail within 1 s.
- Logs from a full test run contain no provider secrets (secret-scanner test).
