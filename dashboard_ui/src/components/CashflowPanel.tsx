import type { Overview } from "../api";
import { money } from "../format";

type Props = {
  overview: Overview;
};

export function CashflowPanel({ overview }: Props) {
  if (!overview.cashflow.has_ledger_activity) {
    return (
      <section className="section sectionSecondary">
        <div className="sectionTitle">Cash flow</div>
        <div className="card cardQuiet">
          <div className="muted">No cash-flow ledger data yet for this window.</div>
        </div>
      </section>
    );
  }

  return (
    <section className="section sectionSecondary">
      <div className="sectionTitle">Cash flow (optional)</div>
      <div className="card cardQuiet">
        <div className="kv">
          <div className="k">Inflows</div>
          <div className="v">{money(overview.cashflow.inflows)}</div>
          <div className="k">Outflows</div>
          <div className="v">{money(overview.cashflow.outflows)}</div>
          <div className="k">Net</div>
          <div className="v">{money(overview.cashflow.net)}</div>
        </div>
        <div className="footnote">Ledger-based. Keep categories consistent for meaningful trends.</div>
      </div>
    </section>
  );
}
