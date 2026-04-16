import React from "react";
import type { ManualSnapshot, Overview, RetirementOverview } from "../api";
import { compactMoney, money, pct, pctMaybe, pctSigned, statusClass } from "../format";

type Props = {
  overview: Overview;
  ret: RetirementOverview;
  snap: ManualSnapshot | null;
};

function trajectoryLabel(k: string): string {
  if (k === "1y") return "1Y";
  if (k === "5y") return "5Y";
  if (k === "10y") return "10Y";
  if (k === "retirement") return "Retirement";
  return k;
}

export function RetirementCard({ overview, ret, snap }: Props) {
  const complete = ret.eval_complete !== false;
  const gv = ret.growth_velocity;
  const showGrowth =
    complete &&
    gv != null &&
    (gv.current_cagr != null || gv.required_annual_return != null);

  return (
    <section className="section">
      <div className="sectionTitle">Retirement</div>
      <div className="card retirement">
        <div className="retTitle">Retirement progress</div>

        {!complete ? (
          <div className="retMain incompleteBlock">
            <div className="muted productQuiet">Not available yet</div>
            <div className="muted retExplain" style={{ marginTop: "0.5rem" }}>
              {ret.status_explanation}
            </div>
            <div className="footnote" style={{ marginTop: "0.75rem" }}>
              Add an IBKR snapshot for {ret.asof_date} to see progress, trajectory, and actions based on your full portfolio.
            </div>
          </div>
        ) : (
          <>
            <div className="retMain">
              <div className="retAmount">
                {compactMoney(ret.current_assets)} / {compactMoney(ret.target_net_worth)}
              </div>
              <div className="retPct">
                {ret.progress_pct != null ? `${(ret.progress_pct * 100).toFixed(1)}%` : "—"}
              </div>
            </div>

            <div className="bar">
              <div
                className="barFill"
                style={{
                  width: `${Math.min(100, Math.max(0, (ret.progress_pct ?? 0) * 100))}%`,
                }}
              />
            </div>

            <div className="retStatusRow">
              <div className={statusClass(ret.status)}>{ret.status}</div>
              <div className="muted retExplain">{ret.status_explanation}</div>
            </div>

            <div className="retGuidance">
              <div className="guidanceTitle">To stay on track</div>
              {ret.required_monthly_contribution != null ? (
                <div className="guidanceValue">{money(ret.required_monthly_contribution)} / month</div>
              ) : (
                <div className="muted productQuiet">Not available yet</div>
              )}
              {ret.monthly_contribution > 0 ? (
                <div className="muted">Current pace: {money(ret.monthly_contribution)} / month</div>
              ) : (
                <div className="muted">Set your current monthly contribution in your plan or manual snapshot to compare.</div>
              )}
            </div>

            <div className="retGuidance">
              <div className="guidanceTitle">Action</div>
              {ret.action_layer.primary === "keep" ? (
                <div className="guidanceValue calmOk">No change needed at this plan setting.</div>
              ) : ret.action_layer.primary === "increase_contribution" && ret.action_layer.increase_contribution ? (
                <>
                  <div className="guidanceValue">
                    Increase by {money(ret.action_layer.increase_contribution.required_increase)} / month
                  </div>
                  {ret.action_layer.adjust_retirement_age ? (
                    <div className="muted">
                      Or keep this pace and retire ~{ret.action_layer.adjust_retirement_age.new_retirement_age.toFixed(1)}{" "}
                      (about +{ret.action_layer.adjust_retirement_age.delta_years.toFixed(1)} years vs plan).
                    </div>
                  ) : null}
                </>
              ) : (
                <div className="muted productQuiet">Not available yet</div>
              )}
            </div>
          </>
        )}

        {showGrowth ? (
          <div className="retGuidance growthQuiet">
            <div className="guidanceTitle">Growth velocity (reference)</div>
            <div className="muted smallMetrics">
              CAGR since plan start: {pctMaybe(gv!.current_cagr)}
              {gv!.required_annual_return == null ? "" : ` · Implied required return: ${pct(gv!.required_annual_return)}`}
              {` · Plan assumed: ${pct(gv!.assumed_annual_return)}`}
            </div>
          </div>
        ) : null}

        <div className="retGuidance behaviorBlock">
          <div className="guidanceTitle">This month (behavior)</div>
          <div className="horizons">
            <div className="hCard">
              <div className="hLabel">1M</div>
              {!snap?.exists ? <div className="hValue">—</div> : <div className="hValue">{money(ret.horizons["1m"].actual)}</div>}
              {!snap?.exists ? (
                <div className="status">Not available yet</div>
              ) : (
                <div className={statusClass(ret.horizons["1m"].status)}>{ret.horizons["1m"].status}</div>
              )}
              <div className="muted">
                {!snap?.exists ? (
                  <>No manual contribution row for this date.</>
                ) : (
                  <>
                    Expected {money(ret.horizons["1m"].expected)} · Actual {money(ret.horizons["1m"].actual)}
                  </>
                )}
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
            </div>
          </div>
        </div>

        <div className="retGuidance trajectoryBlock">
          <div className="guidanceTitle">Trajectory (1Y · 5Y · 10Y · Retirement)</div>
          <div className="horizons">
            {(["1y", "5y", "10y", "retirement"] as const).map((k) => {
              const h = ret.horizons[k];
              const pv = h.projected_value;
              const gap = h.gap_pct;
              return (
                <div key={k} className="hCard">
                  <div className="hLabel">{trajectoryLabel(k)}</div>
                  {!complete || pv == null ? (
                    <div className="hValue muted productQuiet">Not available yet</div>
                  ) : (
                    <div className="hValue">{money(pv)}</div>
                  )}
                  {!complete || h.status == null ? (
                    <div className="status">—</div>
                  ) : (
                    <div className={statusClass(h.status)}>{h.status}</div>
                  )}
                  <div className="muted">
                    Gap vs plan:{" "}
                    {!complete || gap == null || !Number.isFinite(gap) ? "—" : pctSigned(gap)}
                  </div>
                </div>
              );
            })}
          </div>
          {complete ? (
            <div className="muted smallMetrics">
              Horizon trend: <span className="mono">{ret.horizons_trend.direction}</span>
            </div>
          ) : null}
        </div>

        <div className="retGuidance">
          <div className="guidanceTitle">Opportunity readiness</div>
          {overview.assets_evaluation_complete && overview.opportunity ? (
            <>
              <div className="kv">
                <div className="k">Deployable capital</div>
                <div className="v">{money(overview.opportunity.deployable_capital)}</div>
                <div className="k">Dry powder</div>
                <div className="v">{pct(overview.opportunity.dry_powder_ratio)}</div>
                <div className="k">Readiness</div>
                <div className="v">{overview.opportunity.readiness}</div>
              </div>
              <div className="muted">{overview.opportunity.guidance}</div>
            </>
          ) : (
            <div className="muted productQuiet">
              {overview.assets_evaluation_complete
                ? "Opportunity readiness not available yet — waiting for a refreshed retirement snapshot."
                : "Opportunity readiness appears after your portfolio total includes IBKR for this date."}
            </div>
          )}
        </div>

        {complete && ret.scenario_analysis ? (
          <div className="retGuidance sectionSecondary">
            <div className="guidanceTitle">Scenario analysis</div>
            <div className="muted smallMetrics">Retirement balance if returns differ (same contribution).</div>
            <div className="kv">
              {ret.scenario_analysis.rows.map((r) => (
                <React.Fragment key={r.annual_return}>
                  <div className="k">{pct(r.annual_return)}</div>
                  <div className="v">{money(r.projected_value)}</div>
                </React.Fragment>
              ))}
            </div>
            {ret.coast_fire_age != null ? (
              <div className="muted smallMetrics">Coast FIRE age (no further contributions): ~{ret.coast_fire_age.toFixed(1)}</div>
            ) : null}
          </div>
        ) : null}
      </div>
    </section>
  );
}
