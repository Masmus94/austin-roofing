from __future__ import annotations

import duckdb
import pandas as pd

from clean_property_records import main as clean_property_records_main
from config import EXPORTS_DIR, PROCESSED_DIR, ensure_directories
from fetch_austin_permits import main as fetch_austin_permits_main
from join_properties import main as join_properties_main
from score_leads import main as score_leads_main
from summarize_permits import main as summarize_permits_main


def print_quality_checks() -> None:
    joined_path = PROCESSED_DIR / "joined_properties.csv"
    leads_path = EXPORTS_DIR / "roofing_leads.csv"
    con = duckdb.connect(database=":memory:")

    metrics = con.execute(
        """
        WITH joined AS (
            SELECT * FROM read_csv_auto(?, header = true)
        ),
        leads AS (
            SELECT * FROM read_csv_auto(?, header = true)
        )
        SELECT
            (SELECT COUNT(*) FROM joined) AS total_properties,
            (SELECT COUNT(*) FROM joined WHERE last_any_permit_year IS NOT NULL) AS matched_permit_history,
            (SELECT COUNT(*) FROM joined WHERE last_any_permit_year IS NULL) AS no_permit_history,
            (SELECT COUNT(*) FROM joined WHERE last_roof_permit_year IS NOT NULL) AS roof_permit_history,
            (SELECT COUNT(*) FROM leads WHERE lead_tier = 'A') AS tier_a_leads,
            (SELECT COUNT(*) FROM leads WHERE lead_tier = 'B') AS tier_b_leads
        """,
        [str(joined_path), str(leads_path)],
    ).fetchone()

    labels = [
        "Total Austin residential properties",
        "Properties with matched permit history",
        "Properties with no permit history",
        "Properties with roof permit history",
        "Tier A leads",
        "Tier B leads",
    ]
    print("\nQuality checks")
    for label, value in zip(labels, metrics):
        print(f"- {label}: {value:,}")


def main() -> pd.DataFrame:
    ensure_directories()
    fetch_austin_permits_main()
    clean_property_records_main()
    summarize_permits_main()
    join_properties_main()
    leads = score_leads_main()
    print_quality_checks()
    return leads


if __name__ == "__main__":
    main()
