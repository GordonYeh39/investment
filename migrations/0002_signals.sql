CREATE TABLE IF NOT EXISTS signal_run (
  signal_run_id INTEGER PRIMARY KEY AUTOINCREMENT,
  asof_date TEXT NOT NULL,
  config_version TEXT NOT NULL,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  status TEXT NOT NULL DEFAULT 'running',
  error TEXT,
  UNIQUE (asof_date, config_version)
);

CREATE TABLE IF NOT EXISTS signal_daily (
  signal_run_id INTEGER NOT NULL,
  asof_date TEXT NOT NULL,
  score INTEGER NOT NULL,
  state TEXT NOT NULL,
  triggered_json TEXT NOT NULL,
  breakdown_json TEXT NOT NULL,
  metrics_json TEXT NOT NULL,
  interpretation_lines_json TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (signal_run_id),
  FOREIGN KEY (signal_run_id) REFERENCES signal_run(signal_run_id)
);

CREATE INDEX IF NOT EXISTS idx_signal_run_asof ON signal_run(asof_date);
