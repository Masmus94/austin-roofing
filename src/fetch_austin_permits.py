from __future__ import annotations

from typing import Iterable

import pandas as pd
import requests
from tqdm import tqdm

from config import RAW_DIR, ensure_directories, load_settings


SELECT_FIELDS = [
    "permit_number",
    "issue_date",
    "calendar_year_issued",
    "permit_class_mapped",
    "permit_class",
    "work_class",
    "permit_location",
    "original_address1",
    "original_city",
    "original_zip",
    "description",
    "tcad_id",
    "legal_description",
    "contractor_company_name",
    "contractor_full_name",
    "contractor_phone",
    "latitude",
    "longitude",
]


def fetch_all_records() -> pd.DataFrame:
    settings = load_settings()
    headers = {}
    if settings.socrata_app_token:
        headers["X-App-Token"] = settings.socrata_app_token

    all_rows: list[dict] = []
    offset = 0
    session = requests.Session()
    progress = tqdm(desc="Fetching Austin permits", unit="rows")

    while True:
        params = {
            "$select": ",".join(SELECT_FIELDS),
            "$limit": settings.socrata_page_size,
            "$offset": offset,
            "$order": "issue_date ASC",
        }
        response = session.get(
            settings.austin_permits_endpoint,
            params=params,
            headers=headers,
            timeout=60,
        )
        response.raise_for_status()
        batch = response.json()
        if not isinstance(batch, Iterable) or not batch:
            break

        all_rows.extend(batch)
        progress.update(len(batch))
        if len(batch) < settings.socrata_page_size:
            break
        offset += settings.socrata_page_size

    progress.close()
    return pd.DataFrame(all_rows, columns=SELECT_FIELDS)


def main() -> pd.DataFrame:
    ensure_directories()
    df = fetch_all_records()
    output_path = RAW_DIR / "austin_permits.csv"
    df.to_csv(output_path, index=False)
    print(f"Saved {len(df):,} permit rows to {output_path}")
    return df


if __name__ == "__main__":
    main()
