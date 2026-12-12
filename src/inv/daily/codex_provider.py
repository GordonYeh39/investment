"""One isolated diagnostic via the official Codex App Server stdio protocol."""

import asyncio
from datetime import datetime, timezone
import json
from tempfile import TemporaryDirectory

from inv.ingest.point import encode
from inv.daily.packet import PROPOSED


def utc():
    return datetime.now(timezone.utc).isoformat()


def unique_fields(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate field")
    return obj


class CodexDiagnostic:
    """No automatic retries. The private host must authorize one included turn."""

    def __init__(self, authorize=None):
        self.authorize = authorize
        self.meta = dict(turns_requested=0, usage=None, cost_usd=None)
        self.used = False

    def verified_settings(self):
        if self.meta.get("auth") != "chatgpt":
            raise ValueError("no authenticated thread")
        return self.meta["model"], self.meta["effort"]

    async def rpc(self, method, params, number):
        self.proc.stdin.write(encode(dict(method=method, params=params, id=number)) + b"\n")
        await self.proc.stdin.drain()
        while True:
            msg = await self.read()
            if msg.get("id") == number:
                if "error" in msg:
                    self.meta["rpc_error"] = [method, msg["error"].get("code")]
                    raise ValueError("RPC rejected")
                return msg["result"]
            if msg.get("method") in (
                "turn/completed",
                "item/completed",
                "thread/tokenUsage/updated",
            ):
                self.early.append(msg)

    async def read(self):
        msg = json.loads(await self.proc.stdout.readline())
        if "method" in msg and ("id" in msg or msg["method"] in ("model/rerouted", "error")):
            self.meta["rejected_event"] = msg["method"]
            raise ValueError("unexpected runtime event")
        return msg

    async def setup(self, cwd):
        await self.rpc(
            "initialize", dict(clientInfo=dict(name="pit_lab", title="PIT", version="1")), 1
        )
        self.proc.stdin.write(b'{"method":"initialized"}\n')
        auth = await self.rpc("account/read", {"refreshToken": False}, 2)
        if (auth.get("account") or {}).get("type") != "chatgpt":
            raise ValueError("subscription auth required")
        model, effort = PROPOSED["diagnostic-62-v1"]
        r = await self.rpc(
            "thread/start",
            dict(
                cwd=cwd,
                model=model,
                ephemeral=True,
                approvalPolicy="never",
                sandbox="read-only",
                config={"model_reasoning_effort": effort},
                baseInstructions="Offline research. Use only supplied evidence. No tools.",
            ),
            3,
        )
        self.meta.update(
            auth="chatgpt",
            model=r["model"],
            effort=r.get("reasoningEffort"),
            provider=r["modelProvider"],
            thread=r["thread"]["id"],
        )
        if (
            self.verified_settings() != (model, effort)
            or r["modelProvider"] != "openai"
            or r["sandbox"]["type"] != "readOnly"
            or r["sandbox"].get("networkAccess")
            or r["cwd"] != cwd
            or r.get("instructionSources")
        ):
            raise ValueError("unverified settings")
        servers = await self.rpc("mcpServerStatus/list", {}, 4)
        if servers["data"] or servers.get("nextCursor"):
            raise ValueError("unexpected tool access")

    async def turn(self, raw):
        from inv.daily.intelligence import Research

        params = dict(
            threadId=self.meta["thread"],
            model=self.meta["model"],
            effort=self.meta["effort"],
            input=[dict(type="text", text=raw.decode(), text_elements=[])],
            outputSchema=Research.model_json_schema(),
        )
        self.meta.update(requested_at=utc(), turns_requested=1, included_usage_authorized=True)
        turn = (await self.rpc("turn/start", params, 5))["turn"]["id"]
        self.meta["turn"] = turn
        while True:
            msg = self.early.pop(0) if self.early else await self.read()
            p = msg.get("params", {})
            if p.get("threadId") != self.meta["thread"]:
                continue
            if p.get("turnId", turn) != turn:
                raise ValueError("foreign turn")
            if msg["method"] == "thread/tokenUsage/updated":
                self.meta["usage"] = p["tokenUsage"]
            if msg["method"] == "item/completed":
                item = p["item"]
                if item["type"] not in ("userMessage", "reasoning", "agentMessage"):
                    raise ValueError("tool or unexpected item")
                if item["type"] == "agentMessage" and item.get("phase") != "commentary":
                    if "raw_answer" in self.meta:
                        raise ValueError("multiple answers")
                    self.meta["raw_answer"] = item["text"]
            if msg["method"] == "turn/completed":
                self.meta["responded_at"] = utc()
                if p["turn"]["id"] != turn or p["turn"]["status"] != "completed":
                    raise ValueError("turn failed")
                return json.loads(self.meta["raw_answer"], object_pairs_hook=unique_fields)

    async def invoke(self, request):
        self.early = []
        with TemporaryDirectory() as cwd:
            args = [
                "codex",
                "app-server",
                "-c",
                'web_search="disabled"',
                "-c",
                "project_doc_max_bytes=0",
            ]
            for key in ("apps", "plugins", "memories", "multi_agent", "shell_tool", "unified_exec"):
                args.extend(["--disable", key])
            self.proc = await asyncio.create_subprocess_exec(
                *args,
                cwd=cwd,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                limit=4 * 1024**2,
            )
            try:
                await asyncio.wait_for(self.setup(cwd), 30)
                if self.authorize is None or self.authorize(request, self.meta.copy()) is not True:
                    raise PermissionError("included usage unverified")
                return await asyncio.wait_for(self.turn(request), 600)
            finally:
                if self.proc.returncode is None:
                    self.proc.kill()
                await self.proc.wait()

    def generate(self, request: bytes):
        if self.used:
            raise ValueError("one attempt only")
        self.used = True
        self.meta["started"] = utc()
        try:
            return asyncio.run(self.invoke(request))
        finally:
            self.meta["finished"] = utc()
