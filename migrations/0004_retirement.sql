CREATE TABLE IF NOT EXISTS retirement_plan (
  plan_id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  dob TEXT NOT NULL,
  plan_start_date TEXT NOT NULL,
  plan_start_assets REAL NOT NULL,
  target_retirement_age INTEGER NOT NULL DEFAULT 55,
  annual_spending_target REAL NOT NULL DEFAULT 150000,
  withdrawal_rate REAL NOT NULL DEFAULT 0.04,
  assumed_annual_return REAL NOT NULL DEFAULT 0.07,
  monthly_contribution REAL NOT NULL DEFAULT 0,
  currency TEXT NOT NULL DEFAULT 'USD',
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (name)
);

CREATE TABLE IF NOT EXISTS retirement_eval_daily (
  eval_id INTEGER PRIMARY KEY AUTOINCREMENT,
  plan_id INTEGER NOT NULL,
  asof_date TEXT NOT NULL,
  current_assets REAL NOT NULL,
  target_net_worth REAL NOT NULL,
  expected_assets_today REAL NOT NULL,
  track_ratio REAL NOT NULL,
  progress_pct REAL NOT NULL,
  delta_assets REAL NOT NULL,
  status TEXT NOT NULL,
  required_monthly_contribution REAL NOT NULL,
  horizons_json TEXT NOT NULL,
  inputs_json TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (plan_id, asof_date),
  FOREIGN KEY (plan_id) REFERENCES retirement_plan(plan_id)
);

CREATE INDEX IF NOT EXISTS idx_retirement_eval_asof ON retirement_eval_daily(asof_date);

