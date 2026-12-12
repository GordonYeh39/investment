"""Offline actual-data audit. Backtrader runs only in its simulated broker."""

import argparse
import json
from pathlib import Path

import backtrader as bt
import numpy as np
import pandas as pd

from inv.experiment import digest, encode
from inv.history import ROOT, market, study
from inv.kernel import COST, VERSIONS, evaluate, signals, simulate


class Reference(bt.Strategy):
    params = (("hold", 5), ("frame", None))

    def __init__(self):
        self.curve = []
        self.fills = []
        self.entered = None

    def next_open(self):
        i = len(self.data) - 1
        if i < 75:
            return
        # Synthetic open is the execution close. Only sizing sees that price.
        if self.position:
            if i - self.entered == self.p.hold:
                self.close()
        else:
            f = self.p.frame.iloc[i - 75 : i]
            if f.SPX.iloc[-1] <= 0.90 * f.SPX.max() and f.VIX.iloc[-1] > 30:
                self.buy(
                    size=self.broker.getcash() / (self.data.open[0] * (1 + COST)) * (1 - 1e-12)
                )

    def notify_order(self, order):
        if order.status == order.Completed:
            i = len(self.data) - 1
            self.fills.append((i, "buy" if order.isbuy() else "sell"))
            if order.isbuy():
                self.entered = i
        elif order.status not in (order.Submitted, order.Accepted):
            raise ValueError(order.getstatusname())

    def next(self):
        if len(self.data) > 75:
            self.curve.append(
                self.broker.getvalue() - self.position.size * self.data.close[0] * COST
            )


def audit(manifest):
    record = json.loads(manifest.read_bytes())
    raw = {}
    for name, key in record["sources"].items():
        data = (ROOT / "raw" / key).read_bytes()
        if digest(data) != key:
            raise ValueError("bad snapshot")
        raw[name] = data
    if study(raw, record["end"]) != record["result"]:
        raise ValueError("legacy replay mismatch")
    frame, checks = market(raw, record["end"])
    bars = pd.DataFrame({k: frame.adj for k in ("open", "high", "low", "close")})
    report = {
        "inputs": checks,
        "end": record["end"],
        "backtrader": bt.__version__,
        "chronological": evaluate(frame),
        "reference": {},
    }
    for v, hold in VERSIONS.items():
        engine = bt.Cerebro(cheat_on_open=True, stdstats=False)
        engine.broker.setcash(1000)
        engine.broker.setcommission(commission=COST)
        engine.adddata(bt.feeds.PandasData(dataname=bars))
        engine.addstrategy(Reference, hold=hold, frame=frame)
        ref = engine.run()[0]
        nav, fills, _ = simulate(frame.adj.to_numpy(), signals(frame), hold)
        if fills != ref.fills:
            raise ValueError("execution dates differ")
        np.testing.assert_allclose(nav, ref.curve, atol=1e-6, rtol=0)
        old = record["result"]["per_side_bps"]["10"]["combined-v1" if hold == 5 else "combined-v2"]
        if old["nav"] != round(float(nav[-1]), 2) or old["fills"] != len(fills):
            raise ValueError("legacy regression")
        report["reference"][v] = {
            "fills": len(fills),
            "marks": len(nav),
            "nav": old["nav"],
            "max_error_usd": float(np.max(np.abs(nav - ref.curve))),
        }
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "manifest", type=Path, nargs="?", default=Path("evidence/spy-2026-12-10.json")
    )
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    result = audit(args.manifest)
    if args.check:
        expected = json.loads(Path("evidence/validation-2026-12-10.json").read_bytes())
        for report in (expected, result):
            for row in report["reference"].values():
                if row.pop("max_error_usd") > 1e-6:
                    raise ValueError("reference exceeds tolerance")
        if result != expected:
            raise ValueError("audit differs from frozen evidence")
        print("Verified SPY history, both strategies, Backtrader and chronological controls.")
    else:
        print(encode(result).decode())
