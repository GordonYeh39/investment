CREATE TABLE IF NOT EXISTS financial_goal (
  goal_id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  kind TEXT NOT NULL DEFAULT 'net_worth',
  currency TEXT NOT NULL DEFAULT 'USD',
  start_date TEXT NOT NULL,
  target_date TEXT NOT NULL,
  start_amount REAL NOT NULL DEFAULT 0,
  target_amount REAL NOT NULL,
  plan_kind TEXT NOT NULL DEFAULT 'linear', -- linear | compound
  annual_assumed_return REAL, -- used only if plan_kind=compound
  horizon_months INTEGER, -- optional: if set, treat as sub-horizon goal independent of target_date
  active INTEGER NOT NULL DEFAULT 1,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS goal_eval_daily (
  eval_id INTEGER PRIMARY KEY AUTOINCREMENT,
  goal_id INTEGER NOT NULL,
  asof_date TEXT NOT NULL,
  expected_amount REAL NOT NULL,
  actual_total_assets REAL NOT NULL,
  progress_pct REAL NOT NULL,
  gap_amount REAL NOT NULL,
  status TEXT NOT NULL,
  required_monthly_contribution REAL,
  inputs_json TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (goal_id, asof_date),
  FOREIGN KEY (goal_id) REFERENCES financial_goal(goal_id)
);

CREATE INDEX IF NOT EXISTS idx_goal_eval_asof ON goal_eval_daily(asof_date);

CREATE TABLE IF NOT EXISTS manual_account (
  account_id INTEGER PRIMARY KEY AUTOINCREMENT,
  institution TEXT NOT NULL,
  name TEXT NOT NULL,
  type TEXT NOT NULL DEFAULT 'other',
  currency TEXT NOT NULL DEFAULT 'USD',
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS manual_balance (
  balance_id INTEGER PRIMARY KEY AUTOINCREMENT,
  account_id INTEGER NOT NULL,
  asof_date TEXT NOT NULL,
  amount REAL NOT NULL,
  source TEXT NOT NULL DEFAULT 'manual',
  notes TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (account_id, asof_date),
  FOREIGN KEY (account_id) REFERENCES manual_account(account_id)
);

CREATE TABLE IF NOT EXISTS ibkr_account (
  ibkr_account_id INTEGER PRIMARY KEY AUTOINCREMENT,
  account_alias TEXT NOT NULL UNIQUE,
  base_currency TEXT NOT NULL DEFAULT 'USD',
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS ibkr_snapshot_daily (
  snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
  ibkr_account_id INTEGER NOT NULL,
  asof_date TEXT NOT NULL,
  total_equity REAL NOT NULL,
  cash REAL NOT NULL DEFAULT 0,
  positions_mv REAL,
  raw_json TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (ibkr_account_id, asof_date),
  FOREIGN KEY (ibkr_account_id) REFERENCES ibkr_account(ibkr_account_id)
);

CREATE TABLE IF NOT EXISTS cashflow_entry (
  entry_id INTEGER PRIMARY KEY AUTOINCREMENT,
  entry_date TEXT NOT NULL,
  amount REAL NOT NULL,
  category TEXT NOT NULL,
  memo TEXT,
  account_id INTEGER,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  FOREIGN KEY (account_id) REFERENCES manual_account(account_id)
);

CREATE INDEX IF NOT EXISTS idx_cashflow_date ON cashflow_entry(entry_date);

CREATE TABLE IF NOT EXISTS important_event (
  event_id INTEGER PRIMARY KEY AUTOINCREMENT,
  asof_date TEXT NOT NULL,
  kind TEXT NOT NULL,
  severity TEXT NOT NULL,
  title TEXT NOT NULL,
  details_json TEXT NOT NULL DEFAULT '{}',
  source TEXT NOT NULL,
  dedupe_key TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (asof_date, dedupe_key)
);

CREATE TABLE IF NOT EXISTS settings_kv (
  key TEXT PRIMARY KEY,
  value_json TEXT NOT NULL,
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS dashboard_refresh_run (
  refresh_run_id INTEGER PRIMARY KEY AUTOINCREMENT,
  asof_date TEXT NOT NULL,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  status TEXT NOT NULL DEFAULT 'running',
  stats_json TEXT NOT NULL DEFAULT '{}',
  error TEXT
);
