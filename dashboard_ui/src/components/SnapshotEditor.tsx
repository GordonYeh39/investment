import type { ManualSnapshot, Overview } from "../api";

type Props = {
  overview: Overview;
  snap: ManualSnapshot | null;
  saving: boolean;
  onSubmit: (e: React.FormEvent<HTMLFormElement>) => void;
  defaultOpen?: boolean;
};

export function SnapshotEditor({ overview, snap, saving, onSubmit, defaultOpen = false }: Props) {
  return (
    <section className="section sectionSecondary">
      <div className="sectionTitle">Manual snapshot</div>
      <div className="card cardQuiet">
        <details open={defaultOpen}>
          <summary className="muted">Update non-IBKR balances + monthly contribution</summary>
          <form className="form" onSubmit={onSubmit} style={{ marginTop: "1rem" }}>
            <div className="formGrid">
              <label>
                <div className="k">As-of date</div>
                <input name="asof_date" type="date" defaultValue={snap?.asof_date ?? overview.asof_date} required />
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
                Manual snapshot updated: <span className="mono">{snap?.updated_at ?? "—"}</span>
              </div>
            </div>
            <div className="muted footnote" style={{ marginTop: "0.75rem" }}>
              IBKR portfolio value is not edited here. Ingest IBKR or use POST /api/ibkr/snapshot, then refresh.
            </div>
          </form>
        </details>
      </div>
    </section>
  );
}
