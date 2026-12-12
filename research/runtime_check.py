"""Read-only official Codex App Server probe. Never request tokens, billing or a model turn."""

import argparse
import json
from pathlib import Path
import subprocess
from datetime import datetime, timezone
import selectors

from inv.daily.archive import publish
from inv.daily.packet import prepare
from inv.ingest.point import digest


def probe():
    proc = subprocess.Popen(
        ["codex", "app-server"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        bufsize=0,
    )
    with selectors.DefaultSelector() as sel:
        sel.register(proc.stdout, selectors.EVENT_READ)

        def call(i, name, args):
            msg = dict(method=name, params=args)
            if i:
                msg["id"] = i
            proc.stdin.write(json.dumps(msg).encode() + b"\n")
            if not i:
                return
            while sel.select(15):
                line = proc.stdout.readline()
                if not line:
                    raise RuntimeError("app-server closed")
                reply = json.loads(line)
                if reply.get("id") == i:
                    return reply.get("result") or {"error_code": reply.get("error", {}).get("code")}
            raise TimeoutError(name)

        try:
            call(
                1,
                "initialize",
                dict(clientInfo=dict(name="research_check", title="Research", version="1.0")),
            )
            call(None, "initialized", {})
            models = call(2, "model/list", dict(limit=100, includeHidden=True))
            account = call(3, "account/read", dict(refreshToken=False)).get("account") or {}
            limits = call(4, "account/rateLimits/read", {})
            return dict(
                auth=account.get("type"),
                plan=account.get("planType"),
                catalog_complete="data" in models and not models.get("nextCursor"),
                candidates={
                    m["model"]: [e["reasoningEffort"] for e in m["supportedReasoningEfforts"]]
                    for m in models.get("data", [])
                    if "astra" in m["model"]
                },
                limit_error=limits.get("error_code"),
                window_minutes=[
                    (limits.get("rateLimits", {}).get(k) or {}).get("windowDurationMins")
                    for k in ("primary", "secondary")
                ],
            )
        finally:
            proc.terminate()
            proc.wait(timeout=5)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("packet", type=Path)
    parser.add_argument("pin")
    args = parser.parse_args()
    policy = Path("research/AI-PORTFOLIO-1.md").read_text().split("## Locked operational check")[0]
    req = prepare(args.packet, args.pin, policy, True)
    start = datetime.now(timezone.utc)
    try:
        status = probe()
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as exc:
        status = {"failure": type(exc).__name__}
    record = dict(
        kind="runtime-preflight",
        day=req["packet"]["session"],
        policy="AI-v1",
        experiment="ECON-01",
        opportunities=[],
        cutoff=req["packet"]["cutoff"],
        packet_digest=args.pin,
        policy_digest=req["policy_digest"],
        prompt=req["prompt"],
        prompt_digest=digest(req["prompt"]),
        started=start.isoformat(),
        completed=datetime.now(timezone.utc).isoformat(),
        catalog=status,
        requested_model="gpt-6.3-astra",
        requested_mode="persistent",
        model_calls=0,
        request_at=None,
        response_at=None,
        answer=None,
        output_digest=None,
        tokens=None,
        charged=None,
        status="NO_INFERENCE",
    )
    print(publish(args.root, record), status)
