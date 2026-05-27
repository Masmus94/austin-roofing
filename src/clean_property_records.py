from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

import pandas as pd
from rapidfuzz import fuzz

from address_utils import build_property_key, clean_text
from config import PROCESSED_DIR, RAW_DIR, ensure_directories


@dataclass(frozen=True)
class ColumnCandidate:
    name: str
    aliases: tuple[str, ...]


PROPERTY_CANDIDATES = (
    ColumnCandidate("account_id", ("account_id", "acct", "account number", "account_num")),
    ColumnCandidate("geo_id", ("geo_id", "geographic_id", "geographic id", "geoid", "prop_id")),
    ColumnCandidate("situs_address", ("situs_address", "property_address", "site_address", "situs addr")),
    ColumnCandidate("situs_city", ("situs_city", "property_city", "site_city", "situs city")),
    ColumnCandidate("situs_zip", ("situs_zip", "property_zip", "site_zip", "zipcode", "zip_code")),
    ColumnCandidate("owner_name", ("owner_name", "owner", "owner name")),
    ColumnCandidate("mailing_address", ("mailing_address", "mail_address", "owner_mailing_address", "mail addr")),
    ColumnCandidate("property_class", ("property_class", "class", "property type")),
    ColumnCandidate("land_use", ("land_use", "landuse", "use_code", "use_description")),
    ColumnCandidate("year_built", ("year_built", "yr_built", "actual_year_built", "built year")),
    ColumnCandidate("living_area_sqft", ("living_area_sqft", "living_area", "living area", "living_sqft", "building_area")),
    ColumnCandidate("improvement_sqft", ("improvement_sqft", "improvement_area", "imprv_sqft", "improvement sqft")),
    ColumnCandidate("market_value", ("market_value", "assessed_value", "total_value", "appraised_value")),
)


IMPROVEMENT_CANDIDATES = (
    ColumnCandidate("account_id", ("account_id", "acct", "account number")),
    ColumnCandidate("geo_id", ("geo_id", "geographic_id", "geographic id", "geoid")),
    ColumnCandidate("year_built", ("year_built", "yr_built", "actual_year_built")),
    ColumnCandidate("living_area_sqft", ("living_area_sqft", "living_area", "living area", "living_sqft")),
    ColumnCandidate("improvement_sqft", ("improvement_sqft", "improvement_area", "imprv_sqft", "area")),
)


def normalize_column_name(value: str) -> str:
    return "".join(ch for ch in value.lower().strip() if ch.isalnum())


def resolve_columns(df: pd.DataFrame, candidates: Iterable[ColumnCandidate]) -> dict[str, str]:
    normalized_to_original = {normalize_column_name(col): col for col in df.columns}
    resolved: dict[str, str] = {}

    for candidate in candidates:
        for alias in candidate.aliases:
            hit = normalized_to_original.get(normalize_column_name(alias))
            if hit:
                resolved[candidate.name] = hit
                break
        if candidate.name in resolved:
            continue

        scored = []
        for column in df.columns:
            score = max(
                fuzz.ratio(normalize_column_name(column), normalize_column_name(alias))
                for alias in candidate.aliases
            )
            scored.append((score, column))

        best_score, best_column = max(scored, default=(0, ""))
        if best_score >= 85:
            resolved[candidate.name] = best_column

    return resolved


def load_csv(path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Missing required file: {path}")
    return pd.read_csv(path, dtype=str, low_memory=False)


def numeric(series: pd.Series) -> pd.Series:
    return pd.to_numeric(series, errors="coerce")


def filter_residential(df: pd.DataFrame) -> pd.DataFrame:
    property_class = df["property_class"].fillna("").str.upper()
    land_use = df["land_use"].fillna("").str.upper()

    residential_mask = (
        property_class.str.contains("RES", na=False)
        | land_use.str.contains("SINGLE", na=False)
        | land_use.str.contains("RES", na=False)
        | land_use.str.contains("FAMILY", na=False)
        | land_use.str.contains("HOMESTEAD", na=False)
    )
    excluded_mask = (
        land_use.str.contains("APART", na=False)
        | land_use.str.contains("MULTI", na=False)
        | property_class.str.contains("COMM", na=False)
        | property_class.str.contains("INDUS", na=False)
    )
    return df[residential_mask & ~excluded_mask].copy()


def map_frame(df: pd.DataFrame, candidates: Iterable[ColumnCandidate]) -> pd.DataFrame:
    resolved = resolve_columns(df, candidates)
    mapped = pd.DataFrame()
    for candidate in candidates:
        source = resolved.get(candidate.name)
        mapped[candidate.name] = df[source] if source else pd.NA
    return mapped


def build_property_master(properties_df: pd.DataFrame, improvements_df: pd.DataFrame) -> pd.DataFrame:
    properties = map_frame(properties_df, PROPERTY_CANDIDATES)
    improvements = map_frame(improvements_df, IMPROVEMENT_CANDIDATES)

    properties["situs_city"] = properties["situs_city"].fillna("").str.upper().str.strip()
    properties = properties[properties["situs_city"] == "AUSTIN"].copy()
    properties = filter_residential(properties)

    improvements["living_area_sqft"] = numeric(improvements["living_area_sqft"])
    improvements["improvement_sqft"] = numeric(improvements["improvement_sqft"])
    improvements["year_built"] = numeric(improvements["year_built"])
    improvements["join_id"] = improvements["geo_id"].fillna("").replace("", pd.NA).fillna(improvements["account_id"])
    improvement_rollup = (
        improvements.dropna(subset=["join_id"])
        .groupby("join_id", dropna=False)
        .agg(
            improvement_year_built=("year_built", "min"),
            improvement_living_area_sqft=("living_area_sqft", "sum"),
            improvement_sqft_total=("improvement_sqft", "sum"),
        )
        .reset_index()
    )

    properties["join_id"] = properties["geo_id"].fillna("").replace("", pd.NA).fillna(properties["account_id"])
    merged = properties.merge(improvement_rollup, on="join_id", how="left")

    merged["year_built"] = numeric(merged["year_built"]).fillna(merged["improvement_year_built"])
    merged["living_area_sqft"] = numeric(merged["living_area_sqft"]).fillna(
        merged["improvement_living_area_sqft"]
    )
    merged["improvement_sqft"] = numeric(merged["improvement_sqft"]).fillna(
        merged["improvement_sqft_total"]
    )
    merged["market_value"] = numeric(merged["market_value"])
    merged["situs_zip"] = merged["situs_zip"].fillna("").astype(str)
    merged["property_key"] = merged.apply(
        lambda row: build_property_key(row["situs_address"], row["situs_zip"]),
        axis=1,
    )
    merged["tcad_id"] = merged["geo_id"].fillna("")
    merged["mailing_address"] = merged["mailing_address"].fillna("")
    merged["owner_name"] = merged["owner_name"].fillna("")

    merged = merged[merged["property_key"] != ""].copy()
    merged["has_year_built"] = merged["year_built"].notna().astype(int)
    merged["has_living_area"] = merged["living_area_sqft"].notna().astype(int)
    merged = merged.sort_values(
        ["has_year_built", "has_living_area", "market_value"],
        ascending=[False, False, False],
    )
    merged = merged.drop_duplicates(subset=["property_key"], keep="first")

    keep_columns = [
        "account_id",
        "geo_id",
        "tcad_id",
        "property_key",
        "owner_name",
        "mailing_address",
        "situs_address",
        "situs_city",
        "situs_zip",
        "property_class",
        "land_use",
        "year_built",
        "living_area_sqft",
        "improvement_sqft",
        "market_value",
    ]
    return merged[keep_columns].reset_index(drop=True)


def main() -> pd.DataFrame:
    ensure_directories()
    properties_path = RAW_DIR / "tcad_properties.csv"
    improvements_path = RAW_DIR / "tcad_improvements.csv"

    properties_df = load_csv(properties_path)
    improvements_df = load_csv(improvements_path)
    property_master = build_property_master(properties_df, improvements_df)

    output_path = PROCESSED_DIR / "property_master.csv"
    property_master.to_csv(output_path, index=False)
    print(f"Saved {len(property_master):,} property rows to {output_path}")
    return property_master


if __name__ == "__main__":
    main()
