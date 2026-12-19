/* generated using openapi-typescript-codegen -- do not edit */
/* istanbul ignore file */
/* tslint:disable */
/* eslint-disable */
export type ProjectBudgetRead = {
    project_id: string;
    total_budget_usd?: (number | null);
    monthly_budget_usd?: (number | null);
    daily_budget_usd?: (number | null);
    alert_threshold_pct?: number;
    alert_webhook_url?: (string | null);
    current_month_spent_usd?: number;
    current_day_spent_usd?: number;
    last_month_reset?: (string | null);
    last_day_reset?: (string | null);
    is_exceeded?: boolean;
    exceeded_message?: (string | null);
};

