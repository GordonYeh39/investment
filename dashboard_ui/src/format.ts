export function money(n: number): string {
  return n.toLocaleString(undefined, { style: "currency", currency: "USD", maximumFractionDigits: 0 });
}

export function compactMoney(n: number): string {
  const abs = Math.abs(n);
  if (abs >= 1_000_000) return `$${(n / 1_000_000).toFixed(1)}M`;
  if (abs >= 1_000) return `$${Math.round(n / 1_000)}K`;
  return money(n);
}

export function pct(n: number): string {
  return `${(n * 100).toFixed(1)}%`;
}

export function pctSigned(n: number): string {
  const s = n >= 0 ? "+" : "";
  return `${s}${(n * 100).toFixed(1)}%`;
}

export function pctMaybe(n: number | null | undefined): string {
  if (n === null || n === undefined || !Number.isFinite(n)) return "—";
  return pct(n);
}

export function statusClass(status: string): string {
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
    case "Incomplete data":
      return "status status-warn";
    case "unavailable":
      return "status status-warn";
    default:
      return "status";
  }
}
