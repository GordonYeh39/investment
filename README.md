# Investment research from a phone

[Daily intelligence and forward checks](research/DAILY-INTEL-01.md) · Collection independent of model access.

**Start here** · [Personal decision review V3](research/PERSONAL-V3.md). Protect combined wealth, compare funded alternatives and keep the final decision with the owner.

[Organized evidence and compact research input](research/INTEL-01.md) · Private on-demand operation. Paid diagnostics paused.

[On-demand steps and unsigned registration](research/OPS-01.md) · Use the controls flag for VTI and QQQ observations. No authorized launch.

[Minimum research lab](research/ECON-01.md) · Historical comparisons, costs, model access and on-demand operating steps.

[Evaluation audit](research/EVALUATION-AUDIT.md) · [Unified lifecycle v1](research/LIFECYCLE.md) · Independent daily valuation, multiple pre-open batches, opportunity records and forecast review. No active AI paper account.

**First daily task** · [Freeze point-in-time information](research/POINT-IN-TIME.md) on a private host even if AI or settlement is blocked. Verify actual capture independently of any task request.

**Paused experiments** · [AI Portfolio plan and evidence](research/AI-2026-12-12.md) · [Paper v2 operating protocol](research/PAPER-V2.md) · [decision mandate](research/AI-PORTFOLIO-1.md). Independent launch approval pending. The existing benchmark workflow does not run the AI portfolio.
[Latest discovery and decision log](research/discovery/2026-12-12.md) · [Frozen sector comparison](research/DISCOVERY-01.md)

**Current private plan** — [Review one authorized snapshot without any account history](research/daily/CURRENT.md). Use separate cohorts for performance.

**Synthetic regression** — [Run the synthetic pipeline and inspect five linked artifacts](research/daily/README.md) · [Private exporter specification](research/daily/EXPORTER.md).

**Primary objective** — net risk-adjusted performance against a frozen alternative. [Comparison levels, private providers and reproducible checks](research/PERFORMANCE.md). Positive paper profit alone never qualifies.

**Agent handoff and project control:** [AGENTS.md](AGENTS.md) · [PLAN.md](PLAN.md) · [STATE.md](STATE.md) · [REVIEWS.md](REVIEWS.md) · [RESEARCH_PRIOR_ART.md](RESEARCH_PRIOR_ART.md). Read these before development and update the checkpoint after verified work.

[EXP-003 outcomes](EXP003.md) · [R0 evidence and decisions](RESEARCH_PRIOR_ART.md#research-supplements) · [Prospective protocol](FORWARD-003.md)

## Phone control
Open [Actions → Run workflow](https://github.com/GordonYeh39/investment/actions/workflows/research-baseline.yml) and select `research/experiment-runner`.

* **review** (default) verifies the last published receipt and reports benchmark NAV, drawdown, costs and gaps. Read only. See the benchmark section, separate from the synthetic test summary.
* **observe-benchmarks** records one eligible observation after a US session closes and before the next open. Allow publication and commit time. After success, run **review** to verify publication. No automatic schedule.
* **legacy-spy** is a separate experiment. Do not use it for the benchmark pilot.

[Paper rules and evaluation](FORWARD-003.md#benchmark-v1-operator-guide) · [Pilot records](prospective/benchmark-v1/records/). Existing commit triggers remain available.

### Earlier SPY controls

Research only. All balances are simulations. No brokerage connection is needed.

1. Select [research/experiment-runner](https://github.com/GordonYeh39/investment/tree/research/experiment-runner) in a phone browser. Edit [RUN.md](https://github.com/GordonYeh39/investment/edit/research/experiment-runner/RUN.md) and commit to that branch with a message starting with `run research`.
2. Open [Actions](https://github.com/GordonYeh39/investment/actions/workflows/research-baseline.yml). Run after an XNYS close and **before the next open**. Allow time for publication and the workflow commit. WAITING means incomplete data and zero new evidence. Retry in the same window when available. Use a fresh run after the next close to settle a previously frozen decision.
3. For an independent historical check, use the message `verify history` instead. It fetches public sources in a read-only job. Normal development commits and PRs run offline tests. No recurring trigger is configured.

[Current protocol and results](VALIDATION.md) · [Prospective attempts](prospective/attempts) · [Historical audit](evidence/validation-2026-12-10.json)

The archived [registry](registry/) includes fields named paper from an earlier reconstruction model. **All legacy records are retrospective.** Two new $1,000 simulated SPY books start only on the first valid observation. Historical runs cannot advance them.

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
