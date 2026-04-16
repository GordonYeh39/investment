-- Opportunity readiness (V1): persisted snapshot on retirement_eval_daily refresh.
ALTER TABLE retirement_eval_daily ADD COLUMN opportunity_json TEXT;
