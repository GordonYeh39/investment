"""Reconcile the existing CRM watch with the 10-Q and prior 10-K. USD millions, retrospective only."""

import json
from pathlib import Path

ACCESSION = "0001108524-26-000260"
SOURCE = "https://www.sec.gov/Archives/edgar/data/1108524/000110852426000260/crm-20261031.htm"
# Signed amounts in the filing's cash flow statement, not P&L investment gains.
BRIDGE = {
    "net income": (2086, 2034),
    "depreciation and amortization": (851, 925),
    "contract cost amortization": (548, 593),
    "stock compensation": (819, 990),
    "strategic investment adjustment": (-263, -431),
    "receivables": (123, 32),
    "contract cost capitalization": (-548, -522),
    "prepaid and other assets": (396, 154),
    "payables and other liabilities": (0, -35),
    "lease liabilities": (-137, -140),
    "unearned revenue": (-1559, -1966),
}


def review(facts):
    if facts["cik"] != 1108524:
        raise ValueError("issuer mismatch")

    def period(year, month, *, annual=False):
        def usd(tag):
            rows = facts["facts"]["us-gaap"][tag]["units"]["USD"]
            values = {
                r["val"]
                for r in rows
                if r["accn"] == ("0001108524-26-000060" if annual else ACCESSION)
                and r["form"] == ("10-K" if annual else "10-Q")
                and r.get("start") == f"{year}-{month:02}-01"
                and r["end"] == ("2026-01-31" if annual else f"{year}-10-31")
            }
            if len(values) != 1:
                raise ValueError("missing or conflicting as-filed fact")
            return values.pop() / 1e6

        revenue = usd("RevenueFromContractWithCustomerExcludingAssessedTax")
        cfo = usd("NetCashProvidedByUsedInOperatingActivities")
        capex = usd("PaymentsToAcquirePropertyPlantAndEquipment")
        if month == 8 and cfo != sum(x[year - 2025] for x in BRIDGE.values()):
            raise ValueError("cash flow statement mismatch")
        return dict(
            revenue=revenue,
            cfo=cfo,
            capex=capex,
            fcf=cfo - capex,
            fcf_margin=(cfo - capex) / revenue,
            operating_margin=usd("OperatingIncomeLoss") / revenue,
            stock_comp=usd("ShareBasedCompensation"),
        )

    result = {}
    for month, label in [(8, "quarter"), (2, "nine_months")]:
        prior, current = (period(y, month) for y in (2025, 2026))
        result[label] = dict(
            prior=prior,
            current=current,
            revenue_growth=current["revenue"] / prior["revenue"] - 1,
            fcf_growth=current["fcf"] / prior["fcf"] - 1,
        )
    # MD&A p.38. Approximate contribution, other acquisitions and FX remain.
    q = result["quarter"]
    q["growth_ex_informatica"] = (q["current"]["revenue"] - 470) / q["prior"]["revenue"] - 1
    q["informatica_share_of_increase"] = 470 / (q["current"]["revenue"] - q["prior"]["revenue"])
    q["cash_bridge_yoy"] = {k: b - a for k, (a, b) in BRIDGE.items()}
    fy = period(2025, 2, annual=True)
    result["prior_q4_fcf"] = fy["fcf"] - result["nine_months"]["prior"]["fcf"]
    return result


if __name__ == "__main__":
    print(json.dumps(review(json.loads(Path(".research/disc/CRM-facts").read_bytes())), indent=2))
