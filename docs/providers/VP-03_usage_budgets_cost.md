# VP-03: Usage Tracking, Budgets & Cost Attribution Verification

## Objective
Verify accurate token usage tracking, cost calculation, budget enforcement, and per-project/provider/model cost attribution.

## Test Criteria

### 1. Usage Recording
- [ ] Records `prompt_tokens`, `completion_tokens`, `total_tokens` per request
- [ ] Attributes usage to: `project_id`, `provider_id`, `model_id`, `task_run_id` (optional)
- [ ] Records timestamp, request latency, success/failure status
- [ ] Streaming requests: aggregates usage from final chunk
- [ ] Failed requests: records usage up to failure (if available)

### 2. Cost Calculation
- [ ] Uses provider/model pricing from `ModelInfo.pricing` (per 1M tokens)
- [ ] Calculates: `prompt_cost`, `completion_cost`, `total_cost` in USD
- [ ] Supports different pricing for input/output/cached tokens
- [ ] Costs rounded to 6 decimal places (micro-dollar precision)
- [ ] Fallback pricing when model pricing unavailable

### 3. Budget Enforcement
- [ ] `ProjectBudget` with `daily_limit_usd`, `monthly_limit_usd`, `total_limit_usd`
- [ ] `BudgetCheckResult` with `allowed: bool`, `remaining_usd`, `limit_usd`, `period`
- [ ] Blocks requests when budget exceeded (returns `BudgetExceededError`)
- [ ] Soft limits: warnings at 80%, 90%, 95% utilization
- [ ] Budget reset at period boundaries (daily at UTC midnight, monthly on 1st)

### 4. Usage Aggregation
- [ ] `get_usage_summary(project_id, period)` returns:
  - Total tokens/cost per provider
  - Total tokens/cost per model
  - Total tokens/cost per task_run (if available)
  - Request count, error rate, avg latency
- [ ] `get_usage_timeseries(project_id, granularity)` for charts
- [ ] Supports filtering by provider, model, date range

### 5. Budget Alerts
- [ ] `BudgetAlert` records created at thresholds
- [ ] Alert types: `WARNING_80`, `WARNING_90`, `WARNING_95`, `EXCEEDED`
- [ ] Webhook/notification integration for alerts
- [ ] Alert deduplication (one per threshold per period)

### 6. Cost Attribution for Orchestration
- [ ] Task run usage aggregated from all node executions
- [ ] Node usage attributed to task run
- [ ] Attempt retries: costs summed, not deduplicated
- [ ] Verification/aggregation nodes tracked separately

### 7. Data Retention
- [ ] Raw usage records: 90 days
- [ ] Aggregated summaries: 1 year
- [ ] Budget alerts: 1 year
- [ ] GDPR-compliant deletion on project removal

## Verification Method
Run `tests/test_usage_tracking.py`:
- `test_usage_recording`
- `test_cost_calculation`
- `test_budget_enforcement`
- `test_usage_aggregation`
- `test_budget_alerts`
- `test_orchestration_cost_attribution`

## Implementation References
- Usage service: `regis/services/usage.py`
- Usage API: `regis/api/v1/usage.py`
- Models: `regis/db/models.py` (UsageRecord, ProjectBudget, BudgetAlert)
- Gateway integration: `regis/providers/gateway.py` (records usage on completion)

## Status
- [x] UsageRecord model with project/provider/model attribution
- [x] ProjectBudget model with daily/monthly/total limits
- [x] BudgetAlert model with threshold tracking
- [x] UsageService with recording, aggregation, budget checks
- [x] Usage API endpoints (summary, timeseries, budgets, alerts)
- [x] Gateway records usage on successful completion
- [ ] Streaming usage aggregation from final chunk
- [ ] Soft limit warnings (80/90/95%)
- [ ] Webhook notifications for budget alerts
- [ ] Automated cost attribution for task runs