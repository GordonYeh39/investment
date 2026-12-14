# Investment research from a phone

**[Start with the five questions](research/PLAYBOOK-01.md)** · Protect long-term after-tax wealth. Use [PERSONAL-V3](research/PERSONAL-V3.md) for funding, tax scenarios and alternatives. Keep private records outside Git. The owner decides.

- [Phone guide](RUN.md) · [Current queue](PLAN.md) · [Verified status](STATE.md) · [Failures and lessons](REVIEWS.md)
- [Data collection](research/POINT-IN-TIME.md) · [Evidence and information gaps](research/INTEL-01.md) · [Five-session question](research/DAILY-INTEL-01.md)
- [Evaluation audit](research/EVALUATION-AUDIT.md) · [Lifecycle](research/LIFECYCLE.md) · [Performance](research/PERFORMANCE.md)
- [Operating contract](AGENTS.md) · [Prior art](RESEARCH_PRIOR_ART.md) · [Historical register](PRIOR_ART_REGISTER.md)

## Reference only

Earlier experiments retain their own rules. None is a current launch instruction. [DISCOVERY-01](research/DISCOVERY-01.md), [ECON-01](research/ECON-01.md), [Paper v2](research/PAPER-V2.md), [OPS-01](research/OPS-01.md), [synthetic regression](research/daily/README.md) and [historical controls](EXP003.md).

## Phone control

Historical benchmark operator reference only. Public workflows do not run private reviews. Do not trigger without separate authority.
Open [Actions → Run workflow](https://github.com/GordonYeh39/investment/actions/workflows/research-baseline.yml) and select `research/experiment-runner`.

* **review** (default) verifies the last published receipt and reports benchmark NAV, drawdown, costs and gaps. Read only. See the benchmark section, separate from the synthetic test summary.
* **observe-benchmarks** records one eligible observation after a US session closes and before the next open. Allow publication and commit time. After success, run **review** to verify publication. No automatic schedule.
* **legacy-spy** is a separate experiment. Do not use it for the benchmark pilot.

[Paper rules and evaluation](FORWARD-003.md#benchmark-v1-operator-guide) · [Pilot records](prospective/benchmark-v1/records/). Existing commit triggers remain available.

### Earlier SPY controls

Historical only. [Verification protocol](VALIDATION.md) · [attempts](prospective/attempts) · [historical audit](evidence/validation-2026-12-10.json). Commit prefixes `run research`, `observe benchmarks` and `verify history` are reserved. Do not use them for normal reviews. [Legacy registry](registry/) fields called paper are retrospective.

## Reproduce locally

Use Python 3.12 on Linux in a clean environment with a private working directory. The last two commands need the original private snapshot restored as described in [HISTORY.md](HISTORY.md).

```bash
python -m pip install -c research.lock -r reference.lock -e '.[dev,dashboard,research]'
python -m pytest -q
python -m inv.history_verify evidence/spy-2026-12-10.json
python -m inv.validate_research --check
```

Without the snapshot, use `python -m inv.history_verify evidence/spy-2026-12-10.json --fresh` and pass the first printed manifest path to `python -m inv.validate_research PATH --check`. Vendor revisions may prevent matching. The legacy index study remains documented in [RESEARCH.md](RESEARCH.md).

Keep financial data, vendor files and credentials out of Git and Actions. The legacy local tools below are separate from the research workflow.

---

## Legacy monitoring system

The YAML sources, target weights and signal thresholds below describe legacy monitoring. They do not define the V3 mandate or the point-in-time collector.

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
Historical V1 scheduling is inactive. No new schedule without explicit authorization.

## Development checks

Use Python 3.12 from the repository root in a virtual environment. Follow the [review skill](.agents/skills/investment-review/SKILL.md) for one focused change at a time.

```bash
python -m pip install -c research.lock -c performance.lock -e '.[dev,dashboard,research,performance,api]'
python -m ruff check --select E9,F,B,PLE src tests research
python -m ruff format --check src/inv/{daily,performance,blind.py} tests/test_{daily,performance,blind,doc_links}.py
python -m pytest -q
python -m inv.daily --synthetic
```

Lint covers Python source, tests and research. Formatting starts with the active review modules to protect archived engine hashes. The tests check local inline Markdown file links and generated daily schemas. External URLs and section anchors require manual review.
