"""Tiny JSON-over-HTTP helpers using only the standard library (no extra dependency)."""

import json
import urllib.error
import urllib.request


class HTTPError(Exception):
    """Raised when a server cannot be reached or answers with an error."""


def post_json(url: str, payload: dict, timeout: float) -> dict:
    data = json.dumps(payload).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    return _send(request, timeout)


def get_json(url: str, timeout: float) -> dict:
    return _send(urllib.request.Request(url), timeout)


def _send(request: urllib.request.Request, timeout: float) -> dict:
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, ValueError) as err:
        raise HTTPError(f"{request.full_url}: {err}") from err
