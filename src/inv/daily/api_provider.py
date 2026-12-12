"""Single-use Responses diagnostics. No orders, account data, retries or fallbacks."""

from dataclasses import asdict, dataclass
from datetime import date, datetime, timezone
from hashlib import sha256
import json
import os
from typing import Literal

from inv.daily.research_output import POLICY, PROMPT, VERSION, Research, validate
from inv.ingest.canonical import digest, encode
from inv.performance.contracts import Record


def now():
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class Task:
    model: str
    effort: str
    inputs: int
    outputs: int
    # USD per million tokens, numerically equal to microdollars per token.
    rate: float
    output_rate: float
    ceiling: int  # microdollars

    def estimate(self, inputs, outputs):
        return self.rate * inputs + self.output_rate * outputs


MINI = "tag-api-v1"
DEEP = "research-api-v1"
TASKS = {
    MINI: Task("gpt-5.4-mini-2026-03-17", "none", 2000, 512, 0.75, 4.5, 100_000),
    DEEP: Task("gpt-6.3-astra", "max", 30000, 10000, 8, 40, 1_000_000),
}
SAMPLE = "Synthetic issuer filed its quarterly report. Ref sample-1."


class Tag(Record):
    ref: Literal["sample-1"]
    event: Literal["filing", "dividend", "other"]


def payload(task, raw):
    spec = TASKS[task]
    if task == MINI:
        if raw != SAMPLE.encode():
            raise ValueError("fixed fixture only")
        schema = Tag
        prompt = "Classify the event and copy the reference."
    else:
        context = json.loads(raw)
        if (context["projection"], context["policy"], context["prompt"]) != (
            VERSION,
            POLICY,
            PROMPT,
        ) or not context["evidence"]:
            raise ValueError("not the reviewed projection")
        schema = Research
        prompt = PROMPT
        raw = encode(dict(context, policy=task))
    return dict(
        model=spec.model,
        reasoning={"effort": spec.effort},
        input=raw.decode(),
        instructions=prompt,
        tools=[],
        truncation="disabled",
        text={
            "format": dict(
                type="json_schema",
                name=schema.__name__,
                schema=schema.model_json_schema(),
                strict=True,
            )
        },
    )


def envelope(task, args):
    options = dict(max_output_tokens=TASKS[task].outputs, store=False, service_tier="default")
    if task == DEEP:
        options["prompt_cache_options"] = {"mode": "explicit", "ttl": "30m"}
    return {**args, **options}


def client():
    import httpx2
    from openai import OpenAI

    return OpenAI(
        api_key=os.environ["OPENAI_API_KEY"],
        base_url="https://api.openai.com/v1",
        max_retries=0,
        timeout=180,
        http_client=httpx2.Client(trust_env=False, follow_redirects=False),
    )


class ApiDiagnostic:
    """reserve must atomically claim a permanent private slot before any API traffic."""

    def __init__(self, task, approved, archive, reserve):
        self.task = task
        self.approved = approved
        self.archive = archive
        self.reserve = reserve
        self.meta = {}

    def generate(self, raw: bytes):
        task = self.task
        spec = TASKS[task]
        record = self.meta
        if record:
            raise RuntimeError("already attempted")
        record.update(
            policy=task,
            experiment="API-01",
            kind="research-diagnostic",
            opportunities=[],
            created=now().isoformat(),
            status="BLOCKED",
            provider="openai-responses",
            source_sha256=sha256(raw).hexdigest(),
            config=asdict(spec),
            billed_usd=None,
            validation="not attempted",
        )
        try:
            args = payload(task, raw)
            if task == DEEP:
                context = json.loads(raw)
                record.update(
                    day=context["session"],
                    cutoff=context["cutoff"],
                    packet_digest=context["packet_digest"],
                )
            request = envelope(task, args)
            record.update(
                request=request,
                input_digest=digest(request),
                policy_digest=digest([task, asdict(spec), args["instructions"], args["text"]]),
            )
            maximum = spec.estimate(spec.inputs, spec.outputs)
            if (
                self.approved["task"] != task
                or self.approved["input_digest"] != record["input_digest"]
                or type(self.approved["micro_usd"]) is not int
                or not maximum <= self.approved["micro_usd"] <= spec.ceiling
                or date.fromisoformat(self.approved["expires"]) != now().date()
                or not os.getenv("OPENAI_API_KEY")
            ):
                raise ValueError("closed authorization")
            record.update(reserved_micro_usd=maximum, approval=self.approved)
            if self.reserve(task) is not True:
                raise RuntimeError("slot unavailable")
            record["status"] = "RESERVED"
            self.archive(record.copy())
            with client() as sdk:
                count = sdk.responses.input_tokens.count(**args).input_tokens
                record["counted_input"] = count
                if type(count) is not int or not 0 < count <= spec.inputs:
                    raise ValueError("input cap")
                record.update(
                    status="UNRESOLVED", counted_max_micro_usd=spec.estimate(count, spec.outputs)
                )
                self.archive(record.copy())
                record["requested_at"] = now().isoformat()
                response = sdk.responses.create(**request)
                result = response.model_dump(mode="json")
                record.update(
                    responded_at=now().isoformat(),
                    response=result,
                    output_digest=digest(result),
                    request_id=response._request_id,
                    validation="invalid",
                )
            usage = result["usage"]
            if (
                result["model"] != spec.model
                or result["reasoning"]["effort"] != spec.effort
                or result["service_tier"] != "default"
                or not result["id"]
                or not 0 < usage["input_tokens"] <= spec.inputs
                or not 0 <= usage["output_tokens"] <= spec.outputs
                or usage["input_tokens_details"].get("cache_write_tokens", 0)
            ):
                raise ValueError("unverified execution or price")
            estimate = spec.estimate(usage["input_tokens"], usage["output_tokens"])
            record.update(
                runtime=dict(model=result["model"], effort=spec.effort, usage=usage),
                uncached_estimate_micro_usd=estimate,
                unused_estimate_micro_usd=maximum - estimate,
                status="REJECTED",
            )
            if result["status"] != "completed" or result.get("error"):
                raise ValueError("incomplete")
            answer = json.loads(response.output_text)
            if task == DEEP:
                validate(answer, context)
            elif Tag.model_validate(answer, strict=True).event != "filing":
                raise ValueError("wrong classification")
            record.update(status="DIAGNOSTIC", validation="structure passed, claim review required")
            return answer
        except Exception as exc:
            record["failure"] = type(exc).__name__
            record["http_status"] = getattr(exc, "status_code", None)
            record.setdefault("request_id", getattr(exc, "request_id", None))
            raise RuntimeError("diagnostic blocked or failed") from None
        finally:
            record["finished"] = now().isoformat()
            self.archive(record)
