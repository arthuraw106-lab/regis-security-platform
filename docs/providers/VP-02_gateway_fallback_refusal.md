# VP-02: Gateway Routing, Fallback & Refusal Detection Verification

## Objective
Verify the gateway correctly routes requests across providers, handles fallbacks on failure/refusal, and detects refusal patterns in responses.

## Test Criteria

### 1. Routing Strategies
- [ ] **Weighted Round-Robin**: Requests distributed by provider weight
- [ ] **Latency-Based**: Route to lowest-latency healthy provider
- [ ] **Priority/Fallback**: Primary → fallback chain on failure
- [ ] **Capability-Aware**: Only route to providers supporting required capabilities (tools, streaming, etc.)

### 2. Fallback Behavior
- [ ] Retries exhausted on primary before fallback
- [ ] Fallback skips unhealthy providers (circuit open)
- [ ] Fallback preserves request context (messages, tools, params)
- [ ] Fallback respects `max_retries` per provider
- [ ] Response indicates which provider succeeded (`provider_id` in metadata)

### 3. Refusal Detection
- [ ] `RefusalDetector` identifies common refusal patterns:
  - "I cannot", "I'm unable to", "I'm not able to"
  - "As an AI language model", "I don't have the ability"
  - "This violates", "I must decline", "I cannot comply"
- [ ] `RefusalResult` includes `is_refusal: bool`, `confidence: float`, `pattern_matched: str`
- [ ] Configurable `RefusalPattern` list (regex + keyword patterns)
- [ ] Refusal treated as retryable failure → triggers fallback
- [ ] Non-refusal errors (rate limit, auth) handled separately

### 4. Circuit Breaker
- [ ] Tracks consecutive failures per provider
- [ ] Opens circuit after `failure_threshold` (default 5)
- [ ] Half-open state allows probe requests
- [ ] Auto-closes after `recovery_timeout` (default 60s)
- [ ] Circuit state exposed via `gateway.get_circuit_state(provider_id)`

### 5. Rate Limiting
- [ ] `TokenBucketRateLimiter` per provider
- [ ] Respects provider `rpm` / `tpm` limits
- [ ] Queues requests when bucket empty (with timeout)
- [ ] Burst allowance for initial requests

### 6. Health Checks
- [ ] Periodic health checks (configurable interval)
- [ ] Unhealthy providers excluded from routing
- [ ] Health check failures count toward circuit breaker

## Verification Method
Run `tests/test_gateway.py`:
- `test_gateway_routing_weighted`
- `test_gateway_fallback_on_error`
- `test_gateway_fallback_on_refusal`
- `test_gateway_refusal_detection`
- `test_gateway_circuit_breaker`
- `test_gateway_rate_limiting`

## Implementation References
- Gateway: `regis/providers/gateway.py`
- RefusalDetector: `regis/providers/gateway.py:RefusalDetector`
- FallbackPolicy: `regis/providers/gateway.py:FallbackPolicy`
- TokenBucketRateLimiter: `regis/providers/gateway.py:TokenBucketRateLimiter`

## Status
- [x] Gateway with weighted round-robin routing
- [x] FallbackPolicy with retry/fallback chain
- [x] RefusalDetector with pattern matching
- [x] TokenBucketRateLimiter
- [x] Circuit breaker (in gateway)
- [ ] Latency-based routing strategy
- [ ] Automated integration tests with stub providers