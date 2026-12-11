# Investment research from a phone

Research only. All balances are simulations. No brokerage connection is needed.

1. Select [research/experiment-runner](https://github.com/GordonYeh39/investment/tree/research/experiment-runner) in a phone browser. Edit [RUN.md](https://github.com/GordonYeh39/investment/edit/research/experiment-runner/RUN.md) and commit to that branch with a message starting with `run research`.
2. Open [Actions](https://github.com/GordonYeh39/investment/actions/workflows/research-baseline.yml). The run summary compares each independent $1,000 paper account and its historical simulation with buy-and-hold. Check the end date and replay status. Wait for the registry commit before starting another run.
3. For development, edit files in GitHub or use a connected coding agent on a topic branch and open a PR. PR tests have read-only permissions. Ordinary pushes to the runner branch run tests only. Manual dispatch becomes available once the workflow exists on the default branch. Only the runner branch writes [public metadata](registry/).

## Longer history and automation

[SPY dividend study, cost sensitivity and private replay](HISTORY.md) covers 2000 onward. It runs separately from the two forward index portfolios.

The workflow includes a Tuesday–Saturday 15:37 UTC trigger for the previous US session. GitHub requires the workflow on the default branch before scheduled execution starts. Until then use the phone trigger above. Scheduled jobs test and update the dedicated runner branch. Protect its write access and keep that branch available. Holidays can repeat a cutoff without adding fills.

## Reproduce from a Git checkout

Use Python 3.12 on Linux in a clean virtual environment.

```bash
python -m pip install -c research.lock -e '.[dev,dashboard,research]'
python -m pytest -q
python -m inv.experiment combined-v1
python -m inv.experiment combined-v2
python -m inv.research_summary
```

Single-version commands register private local runs in ignored `.research/` and replay immediately. The summary reads the public Git registry. To update a local copy of those public cohorts run `./research.sh`. To replay one public observation without advancing it run

```bash
python -m inv.experiment combined-v1 --replay registry/20261211T214409446877Z-554b7e8964db4b6fb86f0e0ec511d810.json
```

[Architecture, assumptions, experiments and recovery](RESEARCH.md) · [Verified Actions run](https://github.com/GordonYeh39/investment/actions/runs/48882033217)

Keep financial data, vendor files and credentials out of Git and Actions. The legacy local tools below are separate from the research workflow.

---

## Legacy monitoring system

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

