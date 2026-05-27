from __future__ import annotations

import pandas as pd

from config import PROCESSED_DIR, ensure_directories


def main() -> pd.DataFrame:
    ensure_directories()
    property_master = pd.read_csv(PROCESSED_DIR / "property_master.csv", low_memory=False)
    permit_summary = pd.read_csv(PROCESSED_DIR / "permit_summary.csv", low_memory=False)

    joined = property_master.merge(permit_summary, on="property_key", how="left")
    output_path = PROCESSED_DIR / "joined_properties.csv"
    joined.to_csv(output_path, index=False)
    print(f"Saved {len(joined):,} joined rows to {output_path}")
    return joined


if __name__ == "__main__":
    main()
