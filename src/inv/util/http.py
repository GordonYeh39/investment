from __future__ import annotations

import logging
from typing import Any, Dict, Optional, Tuple

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


class HttpError(RuntimeError):
    pass


def _httpx_client(timeout_s: float = 30.0) -> httpx.Client:
    return httpx.Client(timeout=httpx.Timeout(timeout_s), follow_redirects=True)


@retry(
    reraise=True,
    stop=stop_after_attempt(5),
    wait=wait_exponential(multiplier=0.5, min=0.5, max=8),
    retry=retry_if_exception_type((httpx.TransportError, httpx.TimeoutException)),
)
def fetch_bytes(url: str, *, headers: Optional[Dict[str, str]] = None) -> Tuple[int, bytes, Dict[str, str]]:
    with _httpx_client() as client:
        resp = client.get(url, headers=headers)
        if resp.status_code >= 400:
            raise HttpError(f"HTTP {resp.status_code} for {url}: {resp.text[:500]}")
        return resp.status_code, resp.content, {k.lower(): v for k, v in resp.headers.items()}


def fetch_text(url: str, *, headers: Optional[Dict[str, str]] = None) -> str:
    status, data, _hdrs = fetch_bytes(url, headers=headers)
    _ = status
    return data.decode("utf-8", errors="replace")


def log_http_error(url: str, exc: BaseException) -> None:
    logger.warning(
        "HTTP fetch failed",
        extra={"structured": {"url": url, "error": str(exc)}},
        exc_info=isinstance(exc, Exception),
    )


def safe_json(obj: Any) -> Any:
    # small helper to keep logs structured-serializable
    if isinstance(obj, (str, int, float, bool)) or obj is None:
        return obj
    if isinstance(obj, dict):
        return {str(k): safe_json(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [safe_json(v) for v in obj]
    return str(obj)
