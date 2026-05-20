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
      </div>
      <div className="pill">
        {ibkrMissing ? "Partial data" : "IBKR + non-IBKR totals"}
      </div>
    </header>
  );
}
