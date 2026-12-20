"""Outbound HTTP. Every call to another service goes through these helpers."""

from __future__ import annotations

from typing import Any

import httpx

TIMEOUT_SECONDS = 5


def get_json(url: str) -> Any:
    response = httpx.get(url, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()


def post_json(url: str, payload: dict[str, Any]) -> Any:
    response = httpx.post(url, json=payload, timeout=TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json() if response.content else None
