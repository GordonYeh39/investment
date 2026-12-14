"""Fictional normalized inputs. No access to expected findings."""

import json
from inv.v4.audit import Window, digest
from inv.v4.contracts import NEEDS


def raw(value):
    return json.dumps(value, sort_keys=True).encode()


def case(mode):
    blobs = []
    sources = {}
    trusted = []
    refs = {}
    day = "2026-01-05"
    close = "2026-01-06T21:00:00Z"
    at = "2026-01-05T13:30:00Z"
    quote = dict(instrument="SYN", currency="USD", price=60, prior=50, eps=3)
    position = dict(
        asset="SYN", currency="USD", units=1, price=60, leverage=2, value=60, weight=0.6
    )
    book = dict(
        currency="USD",
        cash=40,
        settled=40,
        buying_power=120,
        pending_debits=5,
        commitments=5,
        available=30,
        posted=0,
        previous_cash=35,
        net_cash_flow=5,
        holdings=[position],
        nav=100,
        gross_exposure=1.2,
        actions_reconciled=True,
    )
    portfolio = dict(books=[dict(book, mandate=m) for m in ["strategic", "finite"]])
    if mode == "cash":
        portfolio["books"][0]["available"] = 120

    def proposal(m):
        opening = dict(
            at=at,
            cost=0,
            traded=0,
            cash=40,
            holdings=[dict(asset="SYN", value=60)],
            actions_reconciled=True,
        )
        review = dict(
            mandate=m,
            opening=opening,
            settled=30,
            posted_contribution=0,
            alternatives=[
                dict(label="hold", friction=0, tax_reserve=None),
                dict(label="buy", buys=[dict(asset="SYN", value=20)], friction=1, tax_reserve=2),
            ],
        )
        return dict(allocation=review, pe=20, assumptions=["USD"], contrary="concentration")

    decision = dict(
        mandate="finite",
        participation="answer",
        choice="hold",
        capital=100,
        benchmark="INDEX",
        benchmark_capital=90 if mode == "capital" else 100,
        end="2026-01-06",
        assumptions="unchanged capital",
        invalidation="cash need",
    )
    payloads = dict(
        A1=dict(quote=quote, change=0 if mode == "false_pass" else 0.2),
        A2=portfolio,
        A3=proposal("strategic"),
        A4=proposal("finite"),
        A5=decision,
    )
    if mode in ("multiple", "valuation", "refused"):
        payloads["A4"]["pe"] = 8
    bad = {
        "stale": "A1",
        "cash": "A2",
        "capital": "A5",
        "valuation": "A4",
        "missing": "A1",
        "bytes": "A2",
        "schema": "A1",
        "session": "A3",
        "multiple": "A5",
        "refused": "A4",
        "false_pass": "A1",
        "unknown": "A1",
        "duplicate": "A1",
        "late": "A1",
        "cycle": "A3",
        "future": "A1",
        "wrong_link": "A4",
    }.get(mode)
    for n, (k, needs) in enumerate(NEEDS.items(), 1):
        when = f"2026-01-05T13:{40 + n}:00Z"
        observed = at
        if k == "A6":
            when = "2026-01-06T21:20:00Z"
            observed = close
            if mode == "early":
                when = observed = "2026-01-06T18:00:00Z"
            loss = mode == "loss"
            outcome = dict(
                decision_digest=refs["A5"]["sha256"],
                benchmark="OTHER" if mode == "changed_benchmark" else "INDEX",
                basis="hypothetical",
                points=[
                    dict(day="2026-01-06", flow=0, wealth=90 if loss else 110, benchmark_wealth=100)
                ],
                fees=0,
                tax=None,
                operating_cost=None,
            )
            value = -0.1 if loss else 0.1
            payloads[k] = dict(
                outcome=outcome,
                total_return=1 if mode == "wrong_return" else value,
                excess_return=value,
                drawdown=min(value, 0),
                volatility=None,
                sharpe=None,
            )
        kind = {"A1": "market", "A2": "snapshot", "A6": "outcome"}.get(k, "support")
        if k == "A1":
            observed = "2025-12-31T21:00:00Z" if mode == "stale" else "2026-01-02T21:00:00Z"
        source = raw(dict(A1=quote, A2=portfolio, A6=payloads.get(k, {}).get("outcome")).get(k, k))
        pin = digest(source)
        if not (mode == "unknown" and k == "A1"):
            sources[pin] = source
        evidence = dict(
            source="independent-" + k,
            kind=kind,
            observed=observed,
            available=close if mode == "future" and k == "A1" else observed,
            sha256=pin,
        )
        trusted.append(evidence)
        key = "file" + k
        blocked = bad in needs or (bad in ("A1", "A2") and k in ("A5", "A6"))
        inputs = [refs[p].copy() for p in needs]
        if mode == "cycle" and k == "A3":
            inputs[0]["artifact_id"] = key
        if mode == "wrong_link" and k == "A4":
            inputs[0]["sha256"] = "0" * 64
        a = dict(
            schema_version="4.1",
            agent_id=k,
            artifact_id=key,
            agent_run_id="run" + k,
            workflow_run_id="w",
            agent_version="1",
            prompt_version="1",
            model_id=None,
            policy_commit="a" * 40,
            trading_date="2026-01-02" if k == "A3" and mode == "session" else day,
            scheduled_at_utc=at if k == "A1" and mode == "late" else when,
            started_at_utc=when,
            completed_at_utc=when,
            data_cutoff_utc=when,
            input_artifacts=inputs,
            execution_status="BLOCKED" if blocked else "PASS",
            validation_status="PASS",
            missing_data=[],
            evidence=[evidence],
            checks={},
            result=None if blocked else payloads[k],
            follow_up=[],
        )
        if mode == "schema" and k == "A1":
            del a["policy_commit"]
        data = raw(a)
        refs[k] = dict(
            producer=k,
            artifact_id=key,
            workflow_run_id="w",
            agent_run_id="run" + k,
            schema_version="4.1",
            sha256=digest(data),
        )
        if mode == "missing" and k == "A1":
            continue
        blobs.append((key, b"!" if mode == "bytes" and k == "A2" else data))
        if mode == "duplicate" and k == "A1":
            blobs.append(blobs[-1])
    return (
        Window(
            workflow_run_id="w",
            trading_date=day,
            policy_commit="a" * 40,
            as_of="2026-01-07T00:00:00Z",
            scheduled={
                **{f"runA{i}": f"2026-01-05T13:4{i}:00Z" for i in range(1, 6)},
                "runA1": at if mode == "late" else "2026-01-05T13:41:00Z",
                "runA6": "2026-01-06T18:00:00Z" if mode == "early" else "2026-01-06T21:20:00Z",
            },
            max_delay_seconds=300,
            expected=list(refs.values()),
            sources=trusted,
        ),
        blobs,
        sources,
    )
