from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
EXPORTS_DIR = DATA_DIR / "exports"


@dataclass(frozen=True)
class Settings:
    socrata_app_token: str | None
    austin_permits_endpoint: str
    current_year: int
    socrata_page_size: int = 50000


def load_settings() -> Settings:
    load_dotenv(PROJECT_ROOT / ".env")
    return Settings(
        socrata_app_token=os.getenv("SOCRATA_APP_TOKEN") or None,
        austin_permits_endpoint=os.getenv(
            "AUSTIN_PERMITS_ENDPOINT",
            "https://data.austintexas.gov/resource/3syk-w9eu.json",
        ),
        current_year=int(os.getenv("CURRENT_YEAR", "2026")),
    )


def ensure_directories() -> None:
    for path in (RAW_DIR, PROCESSED_DIR, EXPORTS_DIR):
        path.mkdir(parents=True, exist_ok=True)
