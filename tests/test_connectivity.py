import json
from datetime import datetime, timezone
from hashlib import sha256

import httpx
import pytest

from inv.daily.connectivity import project, run
from inv.ingest.point import private

NOW = datetime(2026, 12, 17, 6, tzinfo=timezone.utc)
VIX = b"DATE,OPEN,HIGH,LOW,CLOSE\n12/16/2026,12,13,11,12.5\n"
BILL = b"""<feed><properties><QUOTE_DATE>2026-12-16</QUOTE_DATE>
<CS_13WK_YIELD_AVG>4</CS_13WK_YIELD_AVG>
<MATURITY_DATE_13WK>2027-03-18</MATURITY_DATE_13WK></properties></feed>"""
RSS = b"""<rss version="2.0"><channel><item><title>Test release</title>
<link>https://www.federalreserve.gov/test</link><description>discard me</description>
<pubDate>Wed, 16 Dec 2026 19:00:00 GMT</pubDate></item></channel></rss>"""


@pytest.mark.parametrize(
    "raw",
    [VIX.replace(b"12.5", x) for x in (b"", b"nan", b"inf")]
    + [VIX.replace(b"CLOSE", b"OTHER"), VIX.replace(b"12/16", b"12/15")],
)
def test_invalid_vix(raw):
    with pytest.raises(ValueError):
        project("volatility", "VIX", raw, NOW)


@pytest.mark.parametrize("stamp", [b"", b"01 Dec", b"30 Dec"])
def test_bad_news(stamp):
    with pytest.raises(ValueError):
        project("rss", "Fed", RSS.replace(b"16 Dec", stamp), NOW)


@pytest.mark.parametrize("code", [200, 503])
def test_public_pipeline(tmp_path, monkeypatch, code):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    with pytest.raises(ValueError, match="private directory"):
        private(tmp_path / "private")

    def get(request):
        host = request.url.host
        data = {"cdn-api.cboe.com": VIX, "home.treasury.gov": BILL, "www.federalreserve.gov": RSS}
        return httpx.Response(code if host == "home.treasury.gov" else 200, content=data[host])

    out = tmp_path / "out"
    with httpx.Client(transport=httpx.MockTransport(get)) as client:
        assert run(out, client, lambda: NOW) == (code == 200)
    for line in (out / "SHA256SUMS").read_text().splitlines():
        pin, name = line.split()
        assert sha256((out / name).read_bytes()).hexdigest() == pin
    raw = (out / "sources.json").read_bytes()
    assert len(json.loads(raw)["sources"]) == 3
    if code != 200:
        assert not (out / "context.json").exists()
        assert json.loads(raw)["sources"][1]["http"] == 503
        return
    ctx = json.loads((out / "context.json").read_bytes())
    assert ctx["sources_sha256"] == sha256(raw).hexdigest()
    assert ctx["indicators"]["bills"]["value"] == 4
    assert ctx["indicators"]["VIX"]["value"] == 12.5
    assert ctx["news"][0]["title"] == "Test release"
    assert "discard me" not in str(ctx)


@pytest.mark.parametrize(
    "raw",
    [
        BILL.replace(b">4<", b"><"),
        BILL.replace(b"12-16", b"12-01"),
        BILL.replace(b"12-16", b"12-18"),
    ],
)
def test_invalid_bill(raw):
    with pytest.raises((ValueError, TypeError)):
        project("treasury", "bills", raw, NOW)
