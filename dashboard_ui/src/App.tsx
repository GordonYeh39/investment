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
          <div className="integrityBanner footnote" style={{ marginBottom: "0.75rem", padding: "10px 12px" }}>
            <div style={{ fontWeight: 600 }}>⚠️ IBKR data missing</div>
            <div className="muted" style={{ marginTop: "4px" }}>
              We can&apos;t evaluate your full investment progress yet.
            </div>
          </div>

          <section className="section">
            <div className="card">
              <div className="sectionTitle">Current known assets</div>
              <div className="muted" style={{ marginBottom: "6px", fontSize: "13px" }}>
                Known assets (excluding IBKR)
              </div>
              <div className="retAmount" style={{ fontSize: "1.85rem", lineHeight: 1.2 }}>
                {data.portfolio.manual_total > 1e-6 ? (
                  money(data.portfolio.manual_total)
                ) : (
                  <span className="muted" style={{ fontSize: "1.25rem" }}>
                    Not entered yet
                  </span>
                )}
              </div>
            </div>
          </section>

          <section className="section sectionSecondary">
            <div className="sectionTitle">This month</div>
            <div className="card cardQuiet">
              {snap?.exists && monthlyActual !== null && monthlyActual > 0 ? (
                <div className="retAmount" style={{ fontSize: "1.35rem" }}>
                  {money(monthlyActual)}
                </div>
              ) : (
                <>
                  <div className="muted">No contribution recorded this month</div>
                  <div className="muted" style={{ marginTop: "8px" }}>
                    → Add this month&apos;s contribution below
                  </div>
                </>
              )}
            </div>
          </section>

          <div style={{ marginTop: "6px", maxWidth: "40rem" }}>
            <SignalBanner overview={data} />
          </div>

          <SnapshotEditor overview={data} snap={snap} saving={saving} onSubmit={submitSnapshot} />
        </>
      )}
    </div>
  );
}
