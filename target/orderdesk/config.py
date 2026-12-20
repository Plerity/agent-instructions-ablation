"""Settings, read from the environment on every call so tests can override them."""

from __future__ import annotations

from dataclasses import dataclass
import os


@dataclass(frozen=True)
class Settings:
    db_path: str
    tax_rate_bps: int
    warehouse_url: str
    webhook_url: str


def get_settings() -> Settings:
    return Settings(
        db_path=os.environ.get("ORDERDESK_DB", "orderdesk.db"),
        tax_rate_bps=int(os.environ.get("ORDERDESK_TAX_BPS", "825")),
        warehouse_url=os.environ.get("ORDERDESK_WAREHOUSE_URL", ""),
        webhook_url=os.environ.get("ORDERDESK_WEBHOOK_URL", ""),
    )
