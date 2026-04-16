export type GoalCard = {
  goal_id: number;
  name: string;
  horizon_label: string;
  target_amount: number;
  expected_amount: number;
  actual_total_assets: number;
  progress_pct: number;
  status: string;
  gap_amount: number;
  required_monthly_contribution?: number | null;
  metrics_trusted?: boolean;
};

export type Overview = {
  asof_date: string;
  goals: GoalCard[];
  cashflow: {
    window_days: number;
    inflows: number;
    outflows: number;
    net: number;
    has_ledger_activity?: boolean;
  };
  important: Array<{ asof_date: string; kind: string; severity: string; title: string; details: Record<string, unknown> }>;
  portfolio: {
    asof_date: string;
    total_assets: number;
    ibkr_total: number;
    manual_total: number;
    ibkr_breakdown: Record<string, number>;
    manual_breakdown: Record<string, number>;
    ibkr_snapshot_status: string;
    ibkr_snapshot_message: string;
    data_gaps: string[];
  };
  signal: {
    asof_date: string;
    ui_title: string;
    ui_subtitle: string;
    engine_state: string;
    score: number;
    triggered: Record<string, boolean>;
  };
  opportunity?: {
    deployable_capital: number;
    dry_powder_ratio: number;
    readiness: string;
    guidance: string;
  } | null;
  assets_evaluation_complete?: boolean;
  assets_evaluation_message?: string;
  evaluation_state?: "FULL" | "PARTIAL_NO_IBKR" | "STALE";
  data_freshness?: { has_ibkr: boolean; ibkr_date: string | null };
  retirement?: Record<string, unknown> & { available?: boolean; reason?: string; flag?: string };
};

export async function fetchOverview(asof?: string): Promise<Overview> {
  const url = asof ? `/api/overview?asof=${encodeURIComponent(asof)}` : "/api/overview";
  const resp = await fetch(url);
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`overview fetch failed: ${resp.status} ${text}`);
  }
  return (await resp.json()) as Overview;
}

export type TrajectoryHorizon = {
  projected_value: number | null;
  status: string | null;
  months?: number;
  expected_value?: number;
  gap_pct?: number | null;
};

export type RetirementOverview = {
  available?: boolean;
  reason?: string;
  flag?: string;
  status_explanation?: string;
  asof_date?: string;
  eval_complete?: boolean;
  eval_incomplete_reason?: string | null;
  target_net_worth: number;
  current_assets: number;
  progress_pct: number | null;
  status: string;
  status_explanation: string;
  required_monthly_contribution: number | null;
  monthly_contribution: number;
  horizons: {
    "1m": {
      expected: number;
      actual: number;
      status: string;
      ytd_contribution?: number;
      consistency?: { months_on_target: number; months_total: number; score: number };
    };
    "1y": TrajectoryHorizon;
    "5y": TrajectoryHorizon;
    "10y": TrajectoryHorizon;
    retirement: TrajectoryHorizon;
  };
  horizons_trend: { direction: string; gaps: Record<string, number> };
  action_layer: {
    primary: string;
    increase_contribution: {
      current_monthly: number;
      required_monthly: number;
      required_increase: number;
    } | null;
    adjust_retirement_age:
      | null
      | { months_needed: number; years_needed: number; new_retirement_age: number; delta_years: number };
  };
  growth_velocity: {
    current_cagr: number | null;
    required_annual_return: number | null;
    assumed_annual_return: number;
  } | null;
  scenario_analysis: { months_to_retirement: number; rows: Array<{ annual_return: number; projected_value: number; pct_of_target: number }> } | null;
  coast_fire_age: number | null;
  cashflow_summary: { window_days: number; inflows: number; outflows: number; net: number };
};

export async function fetchRetirementOverview(asof?: string): Promise<RetirementOverview> {
  const url = asof ? `/api/retirement/overview?asof=${encodeURIComponent(asof)}` : "/api/retirement/overview";
  const resp = await fetch(url);
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`retirement overview fetch failed: ${resp.status} ${text}`);
  }
  return (await resp.json()) as RetirementOverview;
}

export type ManualSnapshot = {
  exists: boolean;
  asof_date?: string;
  robinhood_total?: number;
  managed_total?: number;
  boa_cash?: number;
  chase_cash?: number;
  monthly_contribution_actual?: number;
  updated_at?: string;
};

export async function fetchLatestSnapshot(): Promise<ManualSnapshot> {
  const resp = await fetch("/api/snapshot/latest");
  if (!resp.ok) throw new Error(`snapshot latest failed: ${resp.status}`);
  return (await resp.json()) as ManualSnapshot;
}

export async function fetchSnapshot(asof?: string): Promise<ManualSnapshot> {
  const url = asof ? `/api/snapshot?asof=${encodeURIComponent(asof)}` : "/api/snapshot";
  const resp = await fetch(url);
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`snapshot fetch failed: ${resp.status} ${text}`);
  }
  return (await resp.json()) as ManualSnapshot;
}

export type ManualSnapshotIn = {
  asof_date: string;
  robinhood_total: number;
  managed_total: number;
  boa_cash: number;
  chase_cash: number;
  monthly_contribution_actual: number;
  notes?: string;
};

export async function upsertSnapshot(body: ManualSnapshotIn): Promise<void> {
  const resp = await fetch("/api/snapshot", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!resp.ok) {
    const text = await resp.text();
    throw new Error(`snapshot upsert failed: ${resp.status} ${text}`);
  }
}
