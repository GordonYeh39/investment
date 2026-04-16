import React, { useEffect, useMemo, useState } from "react";
import {
  fetchLatestSnapshot,
  fetchOverview,
  fetchRetirementOverview,
  upsertSnapshot,
  type ManualSnapshot,
  type ManualSnapshotIn,
  type Overview,
  type RetirementOverview,
} from "./api";

function money(n: number): string {
  return n.toLocaleString(undefined, { style: "currency", currency: "USD", maximumFractionDigits: 0 });
}

function compactMoney(n: number): string {
  const abs = Math.abs(n);
  if (abs >= 1_000_000) return `$${(n / 1_000_000).toFixed(1)}M`;
  if (abs >= 1_000) return `$${Math.round(n / 1_000)}K`;
  return money(n);
}

function pct(n: number): string {
  return `${(n * 100).toFixed(1)}%`;
}

function pctSigned(n: number): string {
  const s = n >= 0 ? "+" : "";
  return `${s}${(n * 100).toFixed(1)}%`;
}

function pctMaybe(n: number | null | undefined): string {
  if (n === null || n === undefined || !Number.isFinite(n)) return "—";
  return pct(n);
}

function statusClass(status: string): string {
  switch (status) {
    case "Ahead":
      return "status status-ahead";
    case "On Track":
      return "status status-ok";
    case "Slightly Behind":
      return "status status-warn";
    case "Behind":
      return "status status-bad";
    case "Critical":
      return "status status-critical";
    default:
      return "status";
  }
}

export function App() {
  const [data, setData] = useState<Overview | null>(null);
  const [ret, setRet] = useState<RetirementOverview | null>(null);
  const [snap, setSnap] = useState<ManualSnapshot | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const asof = useMemo(() => {
    const qs = new URLSearchParams(window.location.search).get("asof");
    return qs || undefined;
  }, []);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      try {
        setError(null);
        const s = await fetchLatestSnapshot();
        const o = await fetchOverview(asof);
        const r = await fetchRetirementOverview(asof);
        if (!cancelled) setData(o);
        if (!cancelled) setRet(r);
        if (!cancelled) setSnap(s);
      } catch (e) {
        if (!cancelled) setError(e instanceof Error ? e.message : String(e));
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [asof]);

  async function submitSnapshot(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const fd = new FormData(e.currentTarget);
    const body: ManualSnapshotIn = {
      asof_date: String(fd.get("asof_date") || ""),
      robinhood_total: Number(fd.get("robinhood_total") || 0),
      managed_total: Number(fd.get("managed_total") || 0),
      boa_cash: Number(fd.get("boa_cash") || 0),
      chase_cash: Number(fd.get("chase_cash") || 0),
      monthly_contribution_actual: Number(fd.get("monthly_contribution_actual") || 0),
    };
    setSaving(true);
    try {
      await upsertSnapshot(body);
      const s = await fetchLatestSnapshot();
      const o = await fetchOverview(asof);
      const r = await fetchRetirementOverview(asof);
      setSnap(s);
      setData(o);
      setRet(r);
    } finally {
      setSaving(false);
    }
  }

  if (error) {
    return (
      <div className="page">
        <div className="card">
          <div className="h1">Dashboard</div>
          <div className="muted">Could not load data.</div>
          <pre className="pre">{error}</pre>
          <div className="muted">
            Hint: run <span className="mono">inv dashboard serve</span> and ensure{" "}
            <span className="mono">inv dashboard refresh</span> has been executed for the as-of date.
          </div>
        </div>
      </div>
    );
  }

  if (!data || !ret) {
    return (
      <div className="page">
        <div className="card">
          <div className="h1">Loading…</div>
          <div className="muted">Pulling your goal-first snapshot.</div>
        </div>
      </div>
    );
  }

  return (
    <div className="page">
      <header className="header">
        <div>
          <div className="h1">Am I on track?</div>
          <div className="muted">As of {data.asof_date} · retirement progress</div>
          {data.portfolio.ibkr_snapshot_status === "missing_for_asof" ? (
            <div className="footnote" style={{ marginTop: "0.5rem", maxWidth: "42rem" }}>
              {data.portfolio.ibkr_snapshot_message}
            </div>
          ) : null}
        </div>
        <div className="pill">
          {data.portfolio.ibkr_snapshot_status === "missing_for_asof" ? "Totals: non-IBKR only" : "IBKR + non-IBKR totals"}
        </div>
      </header>

      <section className="section">
        <div className="sectionTitle">Update snapshot (30 seconds)</div>
        <div className="card">
          <form className="form" onSubmit={submitSnapshot}>
            <div className="formGrid">
              <label>
                <div className="k">As-of date</div>
                <input name="asof_date" type="date" defaultValue={snap?.asof_date ?? data.asof_date} required />
              </label>
              <label>
                <div className="k">Robinhood total</div>
                <input name="robinhood_total" type="number" inputMode="decimal" defaultValue={snap?.robinhood_total ?? 0} />
              </label>
              <label>
                <div className="k">Managed total</div>
                <input name="managed_total" type="number" inputMode="decimal" defaultValue={snap?.managed_total ?? 0} />
              </label>
              <label>
                <div className="k">BoA cash</div>
                <input name="boa_cash" type="number" inputMode="decimal" defaultValue={snap?.boa_cash ?? 0} />
              </label>
              <label>
                <div className="k">Chase cash</div>
                <input name="chase_cash" type="number" inputMode="decimal" defaultValue={snap?.chase_cash ?? 0} />
              </label>
              <label>
                <div className="k">This month contribution (actual)</div>
                <input
                  name="monthly_contribution_actual"
                  type="number"
                  inputMode="decimal"
                  defaultValue={snap?.monthly_contribution_actual ?? 0}
                />
              </label>
            </div>
            <div className="formRow">
              <button className="btn" type="submit" disabled={saving}>
                {saving ? "Saving…" : "Save & refresh"}
              </button>
              <div className="muted">
                Last updated: <span className="mono">{snap?.updated_at ?? "—"}</span>
              </div>
            </div>
            <div className="muted footnote" style={{ marginTop: "0.75rem" }}>
              IBKR portfolio value is not edited here. Use ingestion or{" "}
              <span className="mono">POST /api/ibkr/snapshot</span>, then refresh.
            </div>
          </form>
        </div>
      </section>

      <section className="section">
        <div className="sectionTitle">Retirement</div>
        <div className="card retirement">
          <div className="retTitle">Retirement progress</div>

          <div className="retMain">
            <div className="retAmount">{compactMoney(ret.current_assets)} / {compactMoney(ret.target_net_worth)}</div>
            <div className="retPct">{(ret.progress_pct * 100).toFixed(1)}%</div>
          </div>

          <div className="bar">
            <div className="barFill" style={{ width: `${Math.min(100, Math.max(0, ret.progress_pct * 100))}%` }} />
          </div>

          <div className="retStatusRow">
            <div className={statusClass(ret.status)}>{ret.status}</div>
            <div className="muted retExplain">{ret.status_explanation}</div>
          </div>

          <div className="retGuidance">
            <div className="guidanceTitle">To stay on track</div>
            <div className="guidanceValue">{money(ret.required_monthly_contribution)} / month</div>
            {ret.monthly_contribution > 0 ? (
              <div className="muted">
                Current: {money(ret.monthly_contribution)} / month
              </div>
            ) : (
              <div className="muted">Set your current monthly contribution to compare.</div>
            )}
          </div>

          <div className="retGuidance">
            <div className="guidanceTitle">Action</div>
            {ret.action_layer.primary === "keep" ? (
              <div className="muted">No change required at this plan setting.</div>
            ) : (
              <>
                <div className="guidanceValue">
                  Increase by {money(ret.action_layer.increase_contribution.required_increase)} / month
                </div>
                <div className="muted">
                  Target: {money(ret.action_layer.increase_contribution.required_monthly)} / month
                </div>
              </>
            )}
            {ret.action_layer.adjust_retirement_age ? (
              <div className="muted">
                Alternative: retire at ~{ret.action_layer.adjust_retirement_age.new_retirement_age.toFixed(1)} (+
                {ret.action_layer.adjust_retirement_age.delta_years.toFixed(1)}y) if contributions stay the same.
              </div>
            ) : null}
          </div>

          <div className="retGuidance">
            <div className="guidanceTitle">Growth velocity</div>
            <div className="muted">
              Current CAGR (since plan start): {pctMaybe(ret.growth_velocity.current_cagr)} · Required return:
              {ret.growth_velocity.required_annual_return == null ? " —" : ` ${pct(ret.growth_velocity.required_annual_return)}`} · Assumed:{" "}
              {pct(ret.growth_velocity.assumed_annual_return)}
            </div>
          </div>

          <div className="retGuidance">
            <div className="guidanceTitle">Opportunity readiness</div>
            {data.opportunity ? (
              <>
                <div className="kv">
                  <div className="k">Deployable capital</div>
                  <div className="v">{money(data.opportunity.deployable_capital)}</div>
                  <div className="k">Dry powder</div>
                  <div className="v">{pct(data.opportunity.dry_powder_ratio)}</div>
                  <div className="k">Readiness</div>
                  <div className="v">{data.opportunity.readiness}</div>
                </div>
                <div className="muted">{data.opportunity.guidance}</div>
              </>
            ) : (
              <div className="muted">
                No opportunity snapshot for this date. Run <span className="mono">inv retirement refresh</span> after{" "}
                <span className="mono">inv db migrate</span>.
              </div>
            )}
          </div>

          <div className="horizons">
            {(["1m", "1y", "5y", "10y", "20y", "retirement"] as const).map((k) => (
              <div key={k} className="hCard">
                <div className="hLabel">{k}</div>
                {k === "1m" ? (
                  <div className="hValue">{money(ret.horizons["1m"].actual)}</div>
                ) : (
                  <div className="hValue">{money(ret.horizons[k].projected_value)}</div>
                )}
                <div className={statusClass(k === "1m" ? ret.horizons["1m"].status : ret.horizons[k].status)}>
                  {k === "1m" ? ret.horizons["1m"].status : ret.horizons[k].status}
                </div>
                {k === "1m" ? (
                  <div className="muted">
                    This month: {money(ret.horizons["1m"].actual)} / {money(ret.horizons["1m"].expected)}
                    {ret.horizons["1m"].ytd_contribution != null ? (
                      <>
                        <br />
                        YTD: {money(ret.horizons["1m"].ytd_contribution)}
                      </>
                    ) : null}
                    {ret.horizons["1m"].consistency ? (
                      <>
                        <br />
                        Consistency: {ret.horizons["1m"].consistency.months_on_target}/{ret.horizons["1m"].consistency.months_total} (
                        {pct(ret.horizons["1m"].consistency.score)})
                      </>
                    ) : null}
                  </div>
                ) : (
                  <div className="muted">Gap vs plan: {ret.horizons[k].gap_pct == null ? "—" : pctSigned(ret.horizons[k].gap_pct)}</div>
                )}
              </div>
            ))}
          </div>

          <div className="muted">
            Horizon trend: <span className="mono">{ret.horizons_trend.direction}</span>
          </div>

          <div className="retGuidance">
            <div className="guidanceTitle">Scenario analysis</div>
            <div className="muted">Retirement outcome under different assumed returns (same contribution).</div>
            <div className="kv">
              {ret.scenario_analysis.rows.map((r) => (
                <React.Fragment key={r.annual_return}>
                  <div className="k">{pct(r.annual_return)}</div>
                  <div className="v">{money(r.projected_value)}</div>
                </React.Fragment>
              ))}
            </div>
            {ret.coast_fire_age != null ? (
              <div className="muted">Coast FIRE age (no further contributions): ~{ret.coast_fire_age.toFixed(1)}</div>
            ) : null}
          </div>
        </div>
      </section>

      <section className="section">
        <div className="sectionTitle">Signal summary</div>
        <div className="card signal">
          <div className="signalTitle">{data.signal.ui_title}</div>
          <div className="muted">{data.signal.ui_subtitle}</div>
        </div>
      </section>

      <section className="section">
        <div className="sectionTitle">Cash flow (last {data.cashflow.window_days} days)</div>
        <div className="card">
          <div className="kv">
            <div className="k">Inflows</div>
            <div className="v">{money(data.cashflow.inflows)}</div>
            <div className="k">Outflows</div>
            <div className="v">{money(data.cashflow.outflows)}</div>
            <div className="k">Net</div>
            <div className="v">{money(data.cashflow.net)}</div>
          </div>
          <div className="footnote">Ledger-based. Keep categories consistent for meaningful trends.</div>
        </div>
      </section>

      <section className="section">
        <div className="sectionTitle">Important information</div>
        <div className="card">
          {data.important.length === 0 ? (
            <div className="muted">No major items for this date.</div>
          ) : (
            <ul className="list">
              {data.important.map((e, idx) => (
                <li key={idx} className={e.severity === "major" ? "major" : ""}>
                  <div className="liTitle">{e.title}</div>
                  <div className="footnote mono">
                    {e.severity} · {e.kind}
                  </div>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>

      <section className="section">
        <div className="sectionTitle">Portfolio summary</div>
        <div className="card">
          <div className="kv">
            <div className="k">Total assets</div>
            <div className="v">{money(data.portfolio.total_assets)}</div>
            <div className="k">IBKR</div>
            <div className="v">{money(data.portfolio.ibkr_total)}</div>
            <div className="k">Manual accounts</div>
            <div className="v">{money(data.portfolio.manual_total)}</div>
          </div>
        </div>
      </section>
    </div>
  );
}
