"""Non-AI single-fund challengers. Preparation never approves or settles a portfolio."""

from datetime import date, datetime, timezone

from inv.performance.contracts import Book
from inv.daily.lifecycle import Batch, Thesis, Forecast, Instruction, horizon_calendar
from inv.daily.packet import prepare
from inv.prospective import CAL

FUNDS = {
    "VTI": "US total market",
    "QQQ": "Nasdaq 100 proxy",
    "SPY": "broad market",
    "MTUM": "momentum",
    "QUAL": "quality",
    "IWD": "value",
}


def control(path, pin: str, symbol: str, prior: Book) -> Batch:
    policy = "life-v1-hold-" + symbol
    packet = prepare(path, pin, policy, False)["packet"]
    day = date.fromisoformat(packet["session"])
    if (
        symbol not in FUNDS
        or not prior.nav.closes
        or not prior.holdings.snapshots
        or prior.holdings.snapshots[-1].at != prior.nav.closes[-1]
        or prior.external.flows
        or prior.scope != "forward"
        or prior.role != "candidate"
        or prior.version != policy
        or prior.nav.closes[-1] != CAL.session_close(CAL.previous_session(day))
        or not any(
            x["identity"] == "price/" + symbol
            and x["status"] == "captured"
            and x["content"]["session"] == packet["market_close_session"]
            for x in packet["manifest"]
        )
    ):
        raise ValueError("ineligible control")
    return draft(symbol, prior, day, pin, datetime.now(timezone.utc))


def draft(symbol: str, prior: Book, day: date, pin: str, frozen: datetime) -> Batch:
    """Pure policy shared with operational replay. No receipt or registration authority."""
    policy = "life-v1-hold-" + symbol
    orders = theses = ()
    if len(prior.nav.closes) == 1:
        if (
            prior.nav.values != (1000,)
            or len(prior.holdings.snapshots) != 1
            or prior.holdings.snapshots[0].cash != 1000
            or prior.holdings.snapshots[0].holdings
        ):
            raise ValueError("wrong funding")
        idea = Thesis(
            opportunity=policy,
            asset=symbol,
            support="ECON-01 implementation control",
            contrary="Exposure can lag market and cash",
            scenarios="Track the published fund net of friction",
            downside="Entire unlevered stake",
            entry_from=day,
            entry_until=day,
            condition="First eligible close",
            horizon="Ongoing, review after 252 returns",
            exit="Mandate termination via reviewed instruction",
            invalidation="Fund closure or material benchmark change",
            alternative="sp500_tr",
            prediction=Forecast(
                target="return",
                claim="Measure realized total return versus S&P 500 TR",
                start=day,
                end=horizon_calendar(day).session_offset(day, 252).date(),
            ),
        )
        theses = (idea,)
        orders = (Instruction(opportunity=policy, action="BUY", size_usd=1000),)
    elif [p.asset for p in prior.holdings.snapshots[-1].holdings] != [symbol]:
        raise ValueError("missing original exposure, no backfill")
    return Batch(
        policy=policy,
        packet=pin,
        frozen=frozen,
        target=day,
        rationale=FUNDS[symbol] + " permanent control",
        theses=theses,
        orders=orders,
    )


if __name__ == "__main__":
    import argparse
    from pathlib import Path

    from inv.daily.archive import freeze_batch
    from inv.performance.providers import _read

    parser = argparse.ArgumentParser(
        description="Freeze one pending control for independent receipt"
    )
    parser.add_argument("root", type=Path)
    parser.add_argument("packet", type=Path)
    parser.add_argument("pin")
    parser.add_argument("symbol", choices=FUNDS)
    parser.add_argument("prior", type=Path, help="Verified registered prior Book JSON")
    args = parser.parse_args()
    try:
        book = Book.model_validate_json(_read(args.prior))
        batch = control(args.packet, args.pin, args.symbol, book)
        print(freeze_batch(args.root, batch))
    except (OSError, ValueError, IndexError, KeyError):
        parser.exit(2, "BLOCKED: verify private prior, session, packet and funding. No receipt.\n")
