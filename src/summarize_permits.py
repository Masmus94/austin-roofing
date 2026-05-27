from __future__ import annotations

import re

import pandas as pd

from address_utils import build_property_key
from config import PROCESSED_DIR, RAW_DIR, ensure_directories


ROOF_PATTERN = re.compile(
    r"\b(roof|reroof|re-roof|shingle|metal roof|flat roof|hail|storm damage|water damage)\b",
    re.IGNORECASE,
)
EXTERIOR_PATTERN = re.compile(
    r"\b(exterior|siding|fascia|soffit|gutter|window|deck|patio|addition|remodel|solar)\b",
    re.IGNORECASE,
)


def _max_year(series: pd.Series) -> float | None:
    valid = series.dropna()
    return float(valid.max()) if not valid.empty else None


def _min_year(series: pd.Series) -> float | None:
    valid = series.dropna()
    return float(valid.min()) if not valid.empty else None


def load_and_clean() -> pd.DataFrame:
    path = RAW_DIR / "austin_permits.csv"
    if not path.exists():
        raise FileNotFoundError(f"Missing required file: {path}")

    df = pd.read_csv(path, dtype=str, low_memory=False)
    for column in [
        "permit_number",
        "permit_class_mapped",
        "permit_class",
        "work_class",
        "permit_location",
        "original_address1",
        "original_city",
        "original_zip",
        "description",
        "tcad_id",
    ]:
        if column not in df.columns:
            df[column] = pd.NA

    df["issue_date"] = pd.to_datetime(df["issue_date"], errors="coerce")
    df["permit_year"] = df["issue_date"].dt.year
    df["source_address"] = df["permit_location"].fillna("").replace("", pd.NA).fillna(df["original_address1"])
    df["source_city"] = df["original_city"].fillna("").str.upper().str.strip()
    df["source_zip"] = df["original_zip"].fillna("")
    df["property_key"] = df.apply(
        lambda row: build_property_key(row["source_address"], row["source_zip"]),
        axis=1,
    )
    df["search_blob"] = (
        df["description"].fillna("")
        + " "
        + df["work_class"].fillna("")
        + " "
        + df["permit_class"].fillna("")
        + " "
        + df["permit_class_mapped"].fillna("")
    )
    df["is_roof_permit"] = df["search_blob"].str.contains(ROOF_PATTERN, na=False)
    df["is_exterior_permit"] = df["search_blob"].str.contains(EXTERIOR_PATTERN, na=False)
    df = df[(df["property_key"] != "") & (df["source_city"].isin(["", "AUSTIN"]))].copy()
    return df


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    grouped = df.groupby("property_key", dropna=False)
    summary = grouped.agg(
        last_any_permit_year=("permit_year", _max_year),
        permit_count=("permit_number", "count"),
        first_seen_permit_year=("permit_year", _min_year),
    ).reset_index()

    roof_summary = (
        df[df["is_roof_permit"]]
        .groupby("property_key", dropna=False)
        .agg(
            last_roof_permit_year=("permit_year", _max_year),
            roof_permit_count=("permit_number", "count"),
        )
        .reset_index()
    )
    exterior_summary = (
        df[df["is_exterior_permit"]]
        .groupby("property_key", dropna=False)
        .agg(
            last_exterior_permit_year=("permit_year", _max_year),
            exterior_permit_count=("permit_number", "count"),
        )
        .reset_index()
    )

    merged = summary.merge(roof_summary, on="property_key", how="left").merge(
        exterior_summary,
        on="property_key",
        how="left",
    )
    for column in ["roof_permit_count", "exterior_permit_count"]:
        merged[column] = merged[column].fillna(0).astype(int)
    return merged


def main() -> pd.DataFrame:
    ensure_directories()
    clean_df = load_and_clean()
    clean_path = PROCESSED_DIR / "permit_raw_clean.csv"
    clean_df.to_csv(clean_path, index=False)

    summary_df = summarize(clean_df)
    output_path = PROCESSED_DIR / "permit_summary.csv"
    summary_df.to_csv(output_path, index=False)
    print(f"Saved {len(summary_df):,} permit summary rows to {output_path}")
    return summary_df


if __name__ == "__main__":
    main()
