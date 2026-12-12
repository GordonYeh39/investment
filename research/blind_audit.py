"""Historical fixture only. No claims of contemporaneous vendor availability."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pandas as pd

from inv import blind, core, kernel
from inv.experiment import digest

PAIR = ("AAPL", "MSFT")
MODEL = "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db"
ROOT = Path(".research/blind")


def panel():
    days = blind.CAL.sessions_in_range("2023-12-01", "2026-01-05")
    frame = pd.DataFrame(index=days)
    for name in (*PAIR, "SPY"):
        frame[name] = core.fund(ROOT / name, days)[0]
    bills = pd.read_csv(core.ROOT / "checkbills", index_col=0, parse_dates=True).DTB3
    frame["WAIT"] = core.cash(days, bills)
    return frame


def cases(frame):
    for first in frame.loc["2025"].groupby(pd.Grouper(freq="MS")).head(1).index:
        cutoff = blind.CAL.session_close(blind.CAL.previous_session(first))
        # Latest-vintage diagnostic only. Never invent historical receipt times.
        raw = frame.loc[blind.lookback(cutoff), list(PAIR)]
        a, b = blind.rounded(raw)
        yield first, cutoff, raw, (a, b)


def infer(path):
    import llama_cpp

    if llama_cpp.__version__ != "0.3.9" or hashlib.sha256(path.read_bytes()).hexdigest() != MODEL:
        raise ValueError("runtime or weights mismatch")
    model = llama_cpp.Llama(model_path=str(path), n_ctx=256, n_threads=1, seed=0, verbose=False)

    def answer(msg):
        model.reset()
        r = model.create_completion(msg, temperature=0, seed=0, max_tokens=6, stop=["<|im_end|>"])
        return r["choices"][0]["text"].strip()

    records = []
    for _, cutoff, raw, (a, b) in cases(panel()):
        prompts = (blind.prompt(a, b), blind.prompt(b, a))
        rec = blind.FrozenChoice(
            scope="historical",
            version="reading-v1",
            pair=PAIR,
            cutoff=cutoff,
            frozen=pd.Timestamp.now(tz="UTC"),
            source_digest=digest(raw.to_csv().encode()),
            model_digest=MODEL,
            prompt_digest=digest(json.dumps(prompts).encode()),
            answers=tuple(answer(msg) for msg in prompts),
        )
        records.append(rec.model_dump(mode="json"))
    with (ROOT / "answers.json").open("x") as f:
        json.dump(records, f, indent=2)


def score():
    frame = panel()
    paths = [ROOT / x for x in (*PAIR, "SPY", "answers.json")] + [core.ROOT / "checkbills"]
    hashes = {p.name: digest(p.read_bytes()) for p in paths}
    frozen = json.loads(paths[3].read_bytes())
    rows = []
    for (first, cutoff, raw, (a, b)), entry in zip(cases(frame), frozen, strict=True):
        r = blind.FrozenChoice.model_validate(entry)
        prompts = (blind.prompt(a, b), blind.prompt(b, a))
        if (
            r.version != "reading-v1"
            or r.scope != "historical"
            or r.pair != PAIR
            or cutoff != r.cutoff
            or r.model_digest != MODEL
            or r.source_digest != digest(raw.to_csv().encode())
            or r.prompt_digest != digest(json.dumps(prompts).encode())
        ):
            raise ValueError("decision mismatch")
        last = blind.CAL.date_to_session(first + pd.offsets.MonthBegin(), direction="next")
        gross = frame.loc[first:last].iloc[1:].prod()

        # Complete round trip using the frozen single-asset kernel.
        def net(name, gross=gross):
            if name == "WAIT":
                return gross[name] - 1
            return (
                kernel.Book().settle("buy", 1, 1).settle("sell", gross[name], 1).equity / 1000 - 1
            )

        rule = PAIR[0] if a > b else PAIR[1] if b > a else "WAIT"
        pick = r.selected()
        blocked = pick == "BLOCKED"
        rows.append(
            {
                "entry": str(first.date()),
                "exit": str(last.date()),
                "answers": r.answers,
                "selected": pick,
                "rule": rule,
                "valid": all(x in {"A", "B", "WAIT"} for x in r.answers),
                "agreement": pick == rule,
                "control_net": net(rule),
                "control_vs_spy": net(rule) - net("SPY"),
                "control_vs_equal": net(rule) - (net(PAIR[0]) + net(PAIR[1])) / 2,
                "net": None if blocked else net(pick),
                "vs_python": None if blocked else net(pick) - net(rule),
                "vs_spy": None if blocked else net(pick) - net("SPY"),
                "vs_equal": None if blocked else net(pick) - (net(PAIR[0]) + net(PAIR[1])) / 2,
            }
        )
    if len(rows) != 12:
        raise ValueError("incomplete year")
    return {
        "scope": "historical reading test only",
        "sources": hashes,
        "model": MODEL,
        "months": len(rows),
        "valid_pairs": sum(x["valid"] for x in rows),
        "consistent": sum(x["selected"] != "BLOCKED" for x in rows),
        "swap_failures": sum(x["valid"] and x["selected"] == "BLOCKED" for x in rows),
        "raw_correct": sum(
            (
                x["answers"][i]
                == ("WAIT" if x["rule"] == "WAIT" else "A" if x["rule"] == PAIR[i] else "B")
            )
            for x in rows
            for i in (0, 1)
        ),
        "agreement": sum(x["agreement"] for x in rows),
        "cases": rows,
    }


if __name__ == "__main__":
    if len(sys.argv) == 2:
        infer(Path(sys.argv[1]))
    else:
        print(json.dumps(score(), indent=2, allow_nan=False))
