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

  const trustGoals =
    (data.evaluation_state === "FULL" ||
      (data.evaluation_state === undefined && data.assets_evaluation_complete !== false)) &&
    data.goals.every((g) => g.metrics_trusted !== false);

  const retirementBlocked =
    data.evaluation_state === "PARTIAL_NO_IBKR" ||
    data.retirement?.available === false ||
    ret.available === false;

  return (
    <div className="page">
      <HeaderSection overview={data} />

      {retirementBlocked ? (
        <div className="integrityBanner footnote" style={{ marginBottom: "0.5rem" }}>
          <div>⚠️ Partial data (IBKR missing)</div>
          <div>Retirement progress unavailable</div>
          <div className="muted" style={{ marginTop: "0.25rem" }}>
            Waiting for IBKR snapshot for this date.
          </div>
        </div>
      ) : null}

      <RetirementCard overview={data} ret={ret} snap={snap} />

      <SignalBanner overview={data} />

      {data.goals.length > 0 ? (
        <section className="section sectionSecondary">
          <div className="sectionTitle">Goals</div>
          {!trustGoals ? (
            <div className="card cardQuiet">
              <div className="muted productQuiet">Goal progress not available yet — waiting for IBKR snapshot for this date.</div>
            </div>
          ) : (
            <div className="grid">
              {data.goals.map((g) => (
                <div key={g.goal_id} className="card cardQuiet">
                  <div className="goalTitle">{g.name}</div>
                  <div className="muted">
                    {g.actual_total_assets.toLocaleString(undefined, { style: "currency", currency: "USD", maximumFractionDigits: 0 })} /{" "}
                    {g.target_amount.toLocaleString(undefined, { style: "currency", currency: "USD", maximumFractionDigits: 0 })}
                  </div>
                  <div
                    className={
                      g.status === "unavailable" || g.status === "Incomplete data" ? "status status-warn" : "status status-ok"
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
    </div>
  );
}
