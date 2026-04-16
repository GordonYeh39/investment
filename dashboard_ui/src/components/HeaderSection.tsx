import type { Overview } from "../api";

type Props = {
  overview: Overview;
};

export function HeaderSection({ overview }: Props) {
  const ibkrMissing = overview.portfolio.ibkr_snapshot_status === "missing_for_asof";
  return (
    <header className="header">
      <div>
        <div className="h1">Am I on track?</div>
        <div className="muted">Evaluated as of {overview.asof_date}</div>
        {!overview.assets_evaluation_complete && overview.assets_evaluation_message ? (
          <div className="footnote" style={{ marginTop: "0.5rem", maxWidth: "42rem" }}>
            {overview.assets_evaluation_message}
          </div>
        ) : null}
        {ibkrMissing ? (
          <div className="footnote" style={{ marginTop: "0.5rem", maxWidth: "42rem" }}>
            {overview.portfolio.ibkr_snapshot_message}
          </div>
        ) : null}
      </div>
      <div className="pill">
        {ibkrMissing ? "Partial data: non-IBKR balances only" : "IBKR + non-IBKR totals"}
      </div>
    </header>
  );
}
