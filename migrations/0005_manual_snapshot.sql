CREATE TABLE IF NOT EXISTS manual_snapshot_daily (
  asof_date TEXT PRIMARY KEY,
  ibkr_total REAL NOT NULL,
  robinhood_total REAL NOT NULL DEFAULT 0,
  managed_total REAL NOT NULL DEFAULT 0,
  boa_cash REAL NOT NULL DEFAULT 0,
  chase_cash REAL NOT NULL DEFAULT 0,
  monthly_contribution_actual REAL NOT NULL DEFAULT 0,
  notes TEXT,
  created_at TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TRIGGER IF NOT EXISTS trg_manual_snapshot_updated_at
AFTER UPDATE ON manual_snapshot_daily
FOR EACH ROW
BEGIN
  UPDATE manual_snapshot_daily
  SET updated_at = datetime('now')
  WHERE asof_date = OLD.asof_date;
END;

