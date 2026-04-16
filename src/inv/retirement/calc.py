from __future__ import annotations

from dataclasses import dataclass
from datetime import date
import math
from typing import Any, Dict, Optional, Tuple


def years_between(d0: date, d1: date) -> float:
    return (d1.toordinal() - d0.toordinal()) / 365.2425


def age_years(*, dob: date, asof: date) -> float:
    return max(0.0, years_between(dob, asof))


def months_between(start: date, end: date) -> int:
    months = (end.year - start.year) * 12 + (end.month - start.month)
    if end.day < start.day:
        months -= 1
    return max(0, months)


def target_net_worth(*, annual_spending_target: float, withdrawal_rate: float) -> float:
    if withdrawal_rate <= 0:
        raise ValueError("withdrawal_rate must be > 0")
    return float(annual_spending_target / withdrawal_rate)

def expected_assets_today_from_anchor(
    *,
    plan_start_assets: float,
    plan_start_date: date,
    asof: date,
    monthly_contribution: float,
    annual_return: float,
) -> float:
    n = months_between(plan_start_date, asof)
    return future_value(
        current_assets=float(plan_start_assets),
        monthly_contribution=float(monthly_contribution),
        annual_return=float(annual_return),
        months=n,
    )


def monthly_rate(annual_return: float) -> float:
    # Deterministic monthly compounding convention
    return (1.0 + float(annual_return)) ** (1.0 / 12.0) - 1.0


def future_value(
    *,
    current_assets: float,
    monthly_contribution: float,
    annual_return: float,
    months: int,
) -> float:
    n = max(int(months), 0)
    i = monthly_rate(annual_return)
    if n == 0:
        return float(current_assets)
    if abs(i) < 1e-12:
        return float(current_assets + monthly_contribution * n)
    g = (1.0 + i) ** n
    return float(current_assets * g + monthly_contribution * ((g - 1.0) / i))


def classify_status(*, ratio: float, age: float) -> str:
    """
    ratio = actual / expected

    Spec thresholds:
    - >= 1.2 -> Ahead
    - >= 0.9 -> On Track
    - >= 0.7 -> Slightly Behind
    - >= 0.5 -> Behind
    - else -> Critical

    Override (psychology guardrail):
    If age < 35, minimum status is Slightly Behind.
    """
    r = float(ratio)
    if r >= 1.2:
        status = "Ahead"
    elif r >= 0.9:
        status = "On Track"
    elif r >= 0.7:
        status = "Slightly Behind"
    elif r >= 0.5:
        status = "Behind"
    else:
        status = "Critical"

    if float(age) < 35.0 and status in {"Behind", "Critical"}:
        return "Slightly Behind"
    return status


def solve_required_monthly_contribution(
    *,
    current_assets: float,
    annual_return: float,
    months_to_target: int,
    target_value: float,
) -> float:
    n = max(int(months_to_target), 1)
    i = monthly_rate(annual_return)
    if abs(i) < 1e-12:
        return float((target_value - current_assets) / n)
    g = (1.0 + i) ** n
    denom = (g - 1.0) / i
    return float((target_value - current_assets * g) / denom)


def solve_required_months_to_target(
    *,
    current_assets: float,
    monthly_contribution: float,
    annual_return: float,
    target_value: float,
    max_months: int = 1200,
) -> Optional[int]:
    """
    Solve for the minimum number of months needed to reach target_value, given:
      FV = P*(1+i)^n + c*((1+i)^n - 1)/i

    Returns None if the target is unreachable under inputs (e.g. P<=0 and c<=0).
    """
    P = float(current_assets)
    c = float(monthly_contribution)
    tgt = float(target_value)
    if tgt <= P:
        return 0
    if P <= 0 and c <= 0:
        return None

    i = monthly_rate(annual_return)
    if abs(i) < 1e-12:
        if c <= 0:
            return None
        n = math.ceil((tgt - P) / c)
        return int(min(max(n, 0), int(max_months)))

    # Closed form using g=(1+i)^n:
    # tgt = (P + c/i)*g - c/i  =>  g = (tgt + c/i)/(P + c/i)
    denom = P + (c / i)
    numer = tgt + (c / i)
    if denom <= 0 or numer <= 0:
        return None
    g = numer / denom
    if g <= 1.0:
        return 0
    n_real = math.log(g) / math.log(1.0 + i)
    if not math.isfinite(n_real):
        return None
    n = int(math.ceil(n_real))
    return int(min(max(n, 0), int(max_months)))


def solve_required_annual_return(
    *,
    current_assets: float,
    monthly_contribution: float,
    months_to_target: int,
    target_value: float,
    lo: float = -0.5,
    hi: float = 0.5,
    iters: int = 80,
) -> Optional[float]:
    """
    Deterministically solve for annual_return r such that FV(P,c,n,r) ~= target_value.
    Returns None if no solution in [lo, hi].
    """
    P = float(current_assets)
    c = float(monthly_contribution)
    n = max(int(months_to_target), 0)
    tgt = float(target_value)
    if n == 0:
        return 0.0 if abs(P - tgt) < 1e-6 else None

    def f(r: float) -> float:
        return future_value(current_assets=P, monthly_contribution=c, annual_return=r, months=n)

    f_lo = f(lo)
    f_hi = f(hi)
    if (f_lo - tgt) * (f_hi - tgt) > 0:
        return None

    a = float(lo)
    b = float(hi)
    for _ in range(int(iters)):
        m = (a + b) / 2.0
        v = f(m)
        if v >= tgt:
            b = m
        else:
            a = m
    return float((a + b) / 2.0)


def coast_fire_age_years(
    *,
    age_years_now: float,
    current_assets: float,
    annual_return: float,
    target_value: float,
    max_years: int = 80,
) -> Optional[float]:
    """
    Age at which assets reach target with NO further contributions (c=0).
    """
    P = float(current_assets)
    tgt = float(target_value)
    if tgt <= P:
        return float(age_years_now)
    i = monthly_rate(annual_return)
    if i <= 0:
        return None
    if P <= 0:
        return None
    g = tgt / P
    n_real = math.log(g) / math.log(1.0 + i)
    if not math.isfinite(n_real) or n_real < 0:
        return None
    years = n_real / 12.0
    if years > float(max_years):
        return None
    return float(age_years_now + years)


def status_explanation(*, status: str, age: float) -> str:
    """
    Simple deterministic explanation templates (no AI).
    """
    a = float(age)
    if status == "Ahead":
        return "You are ahead. Keep your routine and avoid overreacting to markets."
    if status == "On Track":
        if a < 35:
            return "You are building your base. At your age, this is within normal range."
        return "You are on track. Consistency matters more than short-term returns."
    if status == "Slightly Behind":
        return "Slightly behind. Small monthly increases can make a big long-term difference."
    if status == "Behind":
        return "Behind. Consider increasing contributions or adjusting the retirement age."
    return "Critical. Focus on savings rate and steady contributions first."


def horizons_payload(
    *,
    current_assets: float,
    monthly_contribution: float,
    annual_return: float,
    target_value: float,
    months_to_retirement: int,
) -> Dict[str, Dict[str, float]]:
    def one(label: str, m: int) -> Tuple[str, Dict[str, float]]:
        pv = future_value(
            current_assets=current_assets,
            monthly_contribution=monthly_contribution,
            annual_return=annual_return,
            months=m,
        )
        return (
            label,
            {
                "months": float(m),
                "projected_value": float(pv),
                "pct_of_target": float(pv / target_value) if target_value > 0 else 0.0,
            },
        )

    out: Dict[str, Dict[str, float]] = {}
    out.update([one("1y", 12)])
    out.update([one("5y", 60)])
    out.update([one("10y", 120)])
    out.update([one("20y", 240)])
    out.update([one("retirement", int(months_to_retirement))])
    return out


@dataclass(frozen=True)
class RetirementEval:
    target_net_worth: float
    current_assets: float
    expected_assets_today: float
    track_ratio: float
    progress_pct: float
    delta_assets: float
    status: str
    status_explanation: str
    required_monthly_contribution: float
    horizons: Dict[str, Dict[str, float]]
    inputs: Dict[str, Any]

