CREATE TABLE IF NOT EXISTS asset (
  asset_id INTEGER PRIMARY KEY AUTOINCREMENT,
  symbol TEXT NOT NULL UNIQUE,
  asset_type TEXT NOT NULL,
  name TEXT,
  currency TEXT NOT NULL DEFAULT 'USD',
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS watchlist (
  watchlist_id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS watchlist_member (
  watchlist_id INTEGER NOT NULL,
  asset_id INTEGER NOT NULL,
  added_at TEXT NOT NULL DEFAULT (datetime('now')),
  notes TEXT,
  PRIMARY KEY (watchlist_id, asset_id),
  FOREIGN KEY (watchlist_id) REFERENCES watchlist(watchlist_id),
  FOREIGN KEY (asset_id) REFERENCES asset(asset_id)
);

CREATE TABLE IF NOT EXISTS price_daily (
  asset_id INTEGER NOT NULL,
  date TEXT NOT NULL,
  open REAL,
  high REAL,
  low REAL,
  close REAL,
  adj_close REAL,
  volume REAL,
  source TEXT NOT NULL,
  fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (asset_id, date, source),
  FOREIGN KEY (asset_id) REFERENCES asset(asset_id)
);

CREATE TABLE IF NOT EXISTS macro_series (
  series_id INTEGER PRIMARY KEY AUTOINCREMENT,
  key TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  frequency TEXT NOT NULL,
  units TEXT,
  source TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS macro_observation (
  series_id INTEGER NOT NULL,
  date TEXT NOT NULL,
  value REAL NOT NULL,
  source_fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (series_id, date),
  FOREIGN KEY (series_id) REFERENCES macro_series(series_id)
);

CREATE TABLE IF NOT EXISTS econ_event (
  event_id INTEGER PRIMARY KEY AUTOINCREMENT,
  country TEXT NOT NULL DEFAULT 'US',
  title TEXT NOT NULL,
  category TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (country, title, category)
);

CREATE TABLE IF NOT EXISTS econ_event_instance (
  event_instance_id INTEGER PRIMARY KEY AUTOINCREMENT,
  event_id INTEGER NOT NULL,
  scheduled_at TEXT NOT NULL,
  period TEXT NOT NULL DEFAULT '',
  importance TEXT NOT NULL DEFAULT 'med',
  source TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (event_id, scheduled_at, period),
  FOREIGN KEY (event_id) REFERENCES econ_event(event_id)
);

CREATE TABLE IF NOT EXISTS news_source (
  source_id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  rss_url TEXT NOT NULL UNIQUE,
  trust_tier INTEGER NOT NULL DEFAULT 2,
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS news_item (
  news_id INTEGER PRIMARY KEY AUTOINCREMENT,
  source_id INTEGER NOT NULL,
  published_at TEXT,
  title TEXT NOT NULL,
  url TEXT NOT NULL UNIQUE,
  summary TEXT,
  content_hash TEXT NOT NULL,
  fetched_at TEXT NOT NULL DEFAULT (datetime('now')),
  FOREIGN KEY (source_id) REFERENCES news_source(source_id)
);

CREATE INDEX IF NOT EXISTS idx_news_item_published_at ON news_item(published_at);
CREATE INDEX IF NOT EXISTS idx_news_item_fetched_at ON news_item(fetched_at);

CREATE TABLE IF NOT EXISTS news_asset_link (
  news_id INTEGER NOT NULL,
  asset_id INTEGER NOT NULL,
  match_method TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (news_id, asset_id),
  FOREIGN KEY (news_id) REFERENCES news_item(news_id),
  FOREIGN KEY (asset_id) REFERENCES asset(asset_id)
);

CREATE TABLE IF NOT EXISTS portfolio (
  portfolio_id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL UNIQUE,
  base_currency TEXT NOT NULL DEFAULT 'USD',
  created_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS position_snapshot (
  snapshot_id INTEGER PRIMARY KEY AUTOINCREMENT,
  portfolio_id INTEGER NOT NULL,
  asof_date TEXT NOT NULL,
  source TEXT NOT NULL,
  notes TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE (portfolio_id, asof_date),
  FOREIGN KEY (portfolio_id) REFERENCES portfolio(portfolio_id)
);

CREATE TABLE IF NOT EXISTS position_snapshot_line (
  snapshot_id INTEGER NOT NULL,
  asset_id INTEGER NOT NULL,
  quantity REAL,
  market_value REAL,
  cost_basis_total REAL,
  currency TEXT NOT NULL DEFAULT 'USD',
  PRIMARY KEY (snapshot_id, asset_id),
  FOREIGN KEY (snapshot_id) REFERENCES position_snapshot(snapshot_id),
  FOREIGN KEY (asset_id) REFERENCES asset(asset_id)
);

CREATE TABLE IF NOT EXISTS allocation_target (
  portfolio_id INTEGER NOT NULL,
  bucket TEXT NOT NULL,
  min_pct REAL NOT NULL,
  target_pct REAL NOT NULL,
  max_pct REAL NOT NULL,
  PRIMARY KEY (portfolio_id, bucket),
  FOREIGN KEY (portfolio_id) REFERENCES portfolio(portfolio_id)
);

CREATE TABLE IF NOT EXISTS asset_bucket_map (
  portfolio_id INTEGER NOT NULL,
  asset_id INTEGER NOT NULL,
  bucket TEXT NOT NULL,
  PRIMARY KEY (portfolio_id, asset_id),
  FOREIGN KEY (portfolio_id) REFERENCES portfolio(portfolio_id),
  FOREIGN KEY (asset_id) REFERENCES asset(asset_id)
);

CREATE TABLE IF NOT EXISTS rule_run (
  rule_run_id INTEGER PRIMARY KEY AUTOINCREMENT,
  asof_date TEXT NOT NULL,
  config_version TEXT NOT NULL,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  status TEXT NOT NULL DEFAULT 'running',
  error TEXT
);

CREATE TABLE IF NOT EXISTS rule_finding (
  rule_run_id INTEGER NOT NULL,
  finding_key TEXT NOT NULL,
  severity TEXT NOT NULL,
  category TEXT NOT NULL,
  horizon TEXT NOT NULL,
  label TEXT NOT NULL,
  details_json TEXT NOT NULL,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  PRIMARY KEY (rule_run_id, finding_key),
  FOREIGN KEY (rule_run_id) REFERENCES rule_run(rule_run_id)
);

CREATE INDEX IF NOT EXISTS idx_rule_finding_run ON rule_finding(rule_run_id);

CREATE TABLE IF NOT EXISTS ingest_run (
  ingest_run_id INTEGER PRIMARY KEY AUTOINCREMENT,
  job_name TEXT NOT NULL,
  started_at TEXT NOT NULL,
  finished_at TEXT,
  status TEXT NOT NULL DEFAULT 'running',
  stats_json TEXT NOT NULL DEFAULT '{}',
  error TEXT
);
