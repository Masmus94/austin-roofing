from __future__ import annotations

import math

import pandas as pd

from config import EXPORTS_DIR, PROCESSED_DIR, ensure_directories, load_settings


TIER_ORDER = {"A": 0, "B": 1, "C": 2, "D": 3}


def _safe_int(value) -> int | None:
    if pd.isna(value):
        return None
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _tier(score: float) -> str:
    if score >= 90:
        return "A"
    if score >= 70:
        return "B"
    if score >= 50:
        return "C"
    return "D"


def score_row(row: pd.Series, current_year: int) -> tuple[float, str]:
    score = 0.0
    notes: list[str] = []

    property_age = _safe_int(row["property_age"])
    years_since_any = _safe_int(row["years_since_any_permit"])
    years_since_roof = _safe_int(row["years_since_roof_permit"])
    living_area = _safe_int(row["living_area_sqft"])
    last_roof_permit_year = _safe_int(row["last_roof_permit_year"])

    if property_age is not None and property_age >= 20:
        score += 25
        notes.append("20+ years old")
    if property_age is not None and property_age >= 30:
        score += 20
        notes.append("30+ years old")
    if property_age is not None and property_age >= 40:
        score += 15
        notes.append("40+ years old")

    no_roof_history = pd.isna(row["last_roof_permit_year"])
    if no_roof_history and property_age is not None and property_age >= 20:
        score += 35
        notes.append("No roof permit found on 20+ year property")
    if years_since_roof is not None and years_since_roof >= 15:
        score += 30
        notes.append("15+ years since roof permit")
    elif no_roof_history:
        score += 30
        notes.append("No roof permit found")
    if years_since_roof is not None and years_since_roof >= 20:
        score += 20
        notes.append("20+ years since roof permit")
    elif no_roof_history:
        score += 20
        notes.append("Roof permit gap unresolved")

    if years_since_any is not None and years_since_any >= 10:
        score += 15
        notes.append("10+ years since any permit")

    if living_area is not None and living_area >= 1800:
        score += 10
        notes.append("1800+ sqft")

    if last_roof_permit_year is not None and current_year - last_roof_permit_year <= 5:
        score -= 60
        notes.append("Recent roof permit within 5 years")

    return score, "; ".join(notes)


def main() -> pd.DataFrame:
    ensure_directories()
    current_year = load_settings().current_year
    df = pd.read_csv(PROCESSED_DIR / "joined_properties.csv", low_memory=False)

    for column in [
        "year_built",
        "living_area_sqft",
        "last_any_permit_year",
        "last_roof_permit_year",
        "last_exterior_permit_year",
        "permit_count",
        "roof_permit_count",
        "exterior_permit_count",
    ]:
        if column in df.columns:
            df[column] = pd.to_numeric(df[column], errors="coerce")

    df["property_age"] = current_year - df["year_built"]
    df.loc[df["year_built"].isna(), "property_age"] = pd.NA
    df["years_since_any_permit"] = current_year - df["last_any_permit_year"]
    df.loc[df["last_any_permit_year"].isna(), "years_since_any_permit"] = df["property_age"]
    df["years_since_roof_permit"] = current_year - df["last_roof_permit_year"]
    df.loc[df["last_roof_permit_year"].isna(), "years_since_roof_permit"] = df["property_age"]

    scored = df.apply(lambda row: score_row(row, current_year), axis=1, result_type="expand")
    df["roof_score"] = scored[0]
    df["scoring_notes"] = scored[1]
    df["lead_tier"] = df["roof_score"].apply(_tier)
    df["tier_rank"] = df["lead_tier"].map(TIER_ORDER)

    export_columns = [
        "owner_name",
        "situs_address",
        "situs_city",
        "situs_zip",
        "mailing_address",
        "property_class",
        "land_use",
        "year_built",
        "property_age",
        "living_area_sqft",
        "last_any_permit_year",
        "last_roof_permit_year",
        "last_exterior_permit_year",
        "permit_count",
        "roof_permit_count",
        "exterior_permit_count",
        "years_since_any_permit",
        "years_since_roof_permit",
        "roof_score",
        "lead_tier",
        "scoring_notes",
        "property_key",
        "tcad_id",
        "geo_id",
    ]
    for column in export_columns:
        if column not in df.columns:
            df[column] = pd.NA

    output = df.sort_values(
        ["tier_rank", "roof_score", "property_age", "living_area_sqft"],
        ascending=[True, False, False, False],
    )[export_columns].reset_index(drop=True)

    output_path = EXPORTS_DIR / "roofing_leads.csv"
    output.to_csv(output_path, index=False)
    print(f"Saved {len(output):,} scored leads to {output_path}")
    return output


if __name__ == "__main__":
    main()
