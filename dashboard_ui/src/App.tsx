import React, { useEffect, useMemo, useState } from "react";
import {
  fetchSnapshot,
  fetchOverview,
  fetchRetirementOverview,
  upsertSnapshot,
  type ManualSnapshot,
  type ManualSnapshotIn,
  type Overview,
  type RetirementOverview,
} from "./api";
import { CashflowPanel } from "./components/CashflowPanel";
import { HeaderSection } from "./components/HeaderSection";
import { RetirementCard } from "./components/RetirementCard";
import { SignalBanner } from "./components/SignalBanner";
import { SnapshotEditor } from "./components/SnapshotEditor";
import { money } from "./format";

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
        const o = await fetchOverview(asof);
        const evalAsof = o.asof_date;
        const r = await fetchRetirementOverview(evalAsof);
        const s = await fetchSnapshot(evalAsof);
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
      const o = await fetchOverview(asof);
      const evalAsof = o.asof_date;
      const r = await fetchRetirementOverview(evalAsof);
      const s = await fetchSnapshot(evalAsof);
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
          <div className="muted">Check that the API is running and this as-of date has been refreshed.</div>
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

  const isPartialMode =
    data.evaluation_state === "PARTIAL_NO_IBKR" || data.portfolio.ibkr_snapshot_status === "missing_for_asof";
  const isFullData = !isPartialMode;

  const trustGoals =
    isFullData &&
    (data.evaluation_state === "FULL" ||
      (data.evaluation_state === undefined && data.assets_evaluation_complete !== false)) &&
    data.goals.every((g) => g.metrics_trusted !== false);

  const monthlyActual =
    snap?.exists && typeof snap.monthly_contribution_actual === "number" ? snap.monthly_contribution_actual : null;

  return (
    <div className="page">
      <HeaderSection overview={data} />

      {isFullData ? (
        <>
          <RetirementCard overview={data} ret={ret} snap={snap} />
          <SignalBanner overview={data} />
          {data.goals.length > 0 ? (
            <section className="section sectionSecondary">
              <div className="sectionTitle">Goals</div>
              {!trustGoals ? (
                <div className="card cardQuiet">
                  <div className="muted productQuiet">
                    Goal progress not available yet — waiting for IBKR snapshot for this date.
                  </div>
                </div>
              ) : (
                <div className="grid">
                  {data.goals.map((g) => (
                    <div key={g.goal_id} className="card cardQuiet">
                      <div className="goalTitle">{g.name}</div>
                      <div className="muted">
                        {g.actual_total_assets.toLocaleString(undefined, {
                          style: "currency",
                          currency: "USD",
                          maximumFractionDigits: 0,
                        })}{" "}
                        /{" "}
                        {g.target_amount.toLocaleString(undefined, {
                          style: "currency",
                          currency: "USD",
                          maximumFractionDigits: 0,
                        })}
                      </div>
                      <div
                        className={
                          g.status === "unavailable" || g.status === "Incomplete data"
                            ? "status status-warn"
                            : "status status-ok"
                        }
                      >
                        {g.status}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </section>
          ) : null}
          <CashflowPanel overview={data} />
          <SnapshotEditor overview={data} snap={snap} saving={saving} onSubmit={submitSnapshot} />
        </>
      ) : (
        <>
          <section className="section">
            <div className="card">
              <div className="h1" style={{ fontSize: "1.25rem", lineHeight: 1.35 }}>
                IBKR data missing
              </div>
              <div className="muted" style={{ marginTop: "0.75rem", maxWidth: "44rem" }}>
                We cannot fully answer &quot;Am I on track?&quot; yet: there is no IBKR snapshot for{" "}
                <span className="mono">{data.asof_date}</span>. Only non-IBKR balances are reliable here; retirement,
                horizons, goals, and contribution-vs-plan labels stay hidden until IBKR exists for this date.
              </div>
              <div className="muted" style={{ marginTop: "1rem", maxWidth: "44rem" }}>
                Ingest IBKR for this as-of date to unlock full analysis (retirement progress, trajectories, opportunity
                readiness, and goal cards).
              </div>
            </div>
          </section>

          <section className="section sectionSecondary">
            <div className="sectionTitle">What we still know</div>
            <div className="card cardQuiet">
              <div className="muted" style={{ marginBottom: "0.5rem" }}>
                Non-IBKR balances (manual snapshot + other accounts in consolidation)
              </div>
              <div className="retAmount" style={{ fontSize: "1.35rem" }}>
                {money(data.portfolio.manual_total)}
              </div>
              <div className="footnote" style={{ marginTop: "0.75rem" }}>
                IBKR equity for this date: not included. Portfolio headline total in the header may mix non-IBKR only
                until IBKR exists — use the figure above as the honest partial subtotal.
              </div>
            </div>
          </section>

          <section className="section sectionSecondary">
            <div className="sectionTitle">This month (behavior)</div>
            <div className="card cardQuiet">
              {snap?.exists ? (
                <>
                  <div className="muted">From your manual snapshot (actual contribution this month)</div>
                  <div className="retAmount" style={{ marginTop: "0.35rem", fontSize: "1.15rem" }}>
                    {monthlyActual !== null ? money(monthlyActual) : "Not available"}
                  </div>
                  <div className="footnote" style={{ marginTop: "0.75rem" }}>
                    Compare-to-plan and &quot;on track&quot; labels for behavior require a full portfolio view; those
                    stay hidden in partial mode.
                  </div>
                </>
              ) : (
                <div className="muted productQuiet">
                  No manual snapshot row for this date — add balances below to record this month&apos;s contribution.
                </div>
              )}
            </div>
          </section>

          <div style={{ marginTop: "0.25rem", marginBottom: "0.25rem" }}>
            <SignalBanner overview={data} />
          </div>

          <SnapshotEditor overview={data} snap={snap} saving={saving} onSubmit={submitSnapshot} />
        </>
      )}
    </div>
  );
}
