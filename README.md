## investment — local-first investment research system (V1)

Deterministic, rules-based, auditable personal investment research system for long-term index investing.

**Not** a trading bot. **Not** an execution system. **No LLMs** required for V1.

### What it does (V1)
- **Ingests daily batch data**: curated market prices, macro indicators, RSS news metadata, portfolio snapshots (CSV import).
- **Normalizes + stores locally** in SQLite with migrations.
- **Runs transparent rules** (config-driven) to generate findings/flags.
- **Emits deterministic reports** (Markdown templates): daily, weekly, portfolio drift.

### Quickstart
Create a virtualenv and install:

```bash
cd investment
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

Initialize the database:

```bash
inv db migrate
```

Run a daily pipeline (ingest → rules → report) for today:

```bash
inv run daily
```

### Deterministic signals (market/macro)
After you have daily prices + macro series ingested into SQLite:

```bash
inv signals daily --asof 2026-04-15
```

This writes:
- `reports/YYYY-MM-DD/signals_daily.json`
- `reports/YYYY-MM-DD/signals_daily.md`

### Goal-first dashboard (V1)

Install API dependencies:

```bash
source .venv/bin/activate
pip install -e ".[dashboard]"
```

Apply migrations (includes dashboard tables), seed a minimal demo dataset, materialize goal evaluations, then start the API:

```bash
inv db migrate
inv dashboard seed-example
inv dashboard refresh
inv dashboard serve
```

Run the UI (separate terminal):

```bash
cd dashboard_ui
npm install
npm run dev
```

Open `http://localhost:5173`.

Notes:
- The UI reads `GET /api/overview` (proxied to `http://127.0.0.1:8000` via Vite).
- Retirement: run `inv retirement seed-example` and `inv retirement refresh`, then UI calls `GET /api/retirement/overview`.
- Manual balances: `POST /api/manual-balances`
- IBKR snapshot: `POST /api/ibkr/snapshot`

### Sample daily workflow (local)
1) Copy `.env.example` → `.env` and set paths/keys as needed.
2) (Optional) Import a broker export CSV:

```bash
inv ingest daily --asof 2026-04-15 --positions-csv ./data/imports/positions/example.csv
```

3) Run rules + render reports for a specific date:

```bash
inv rules run --asof 2026-04-15
inv report daily --asof 2026-04-15
inv report portfolio-drift --asof 2026-04-15
```

Notes:
- Macro ingest (`configs/sources/macro_fred.yaml`) requires `FRED_API_KEY` in `.env`.
- Market ingest uses Stooq daily CSV endpoints (`configs/sources/market_stooq.yaml`) and needs network access on the machine running the job.

### Tests

```bash
pytest -q
```

### Configuration
- **App**: `configs/app.yaml`
- **Sources**: `configs/sources/*`
- **Portfolio**: `configs/portfolio/*`
- **Rules**: `configs/rules/*`

Secrets go in env vars; see `.env.example`.

### Data & outputs
- **SQLite DB**: `data/investment.sqlite3` (local)
- **Raw payloads (optional)**: `data/raw/`
- **Reports**: `reports/YYYY-MM-DD/*.md`

### Scheduling (macOS)
For V1, prefer `launchd` or `cron` calling `inv run daily` once per day.

