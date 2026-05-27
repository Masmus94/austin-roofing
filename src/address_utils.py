from __future__ import annotations

import re
from typing import Any

import pandas as pd
import usaddress


SUFFIX_REPLACEMENTS = {
    "STREET": "ST",
    "AVENUE": "AVE",
    "ROAD": "RD",
    "DRIVE": "DR",
    "LANE": "LN",
    "BOULEVARD": "BLVD",
    "COURT": "CT",
    "PLACE": "PL",
    "CIRCLE": "CIR",
    "TERRACE": "TER",
    "PARKWAY": "PKWY",
    "HIGHWAY": "HWY",
    "TRAIL": "TRL",
}

DIR_REPLACEMENTS = {
    "NORTH": "N",
    "SOUTH": "S",
    "EAST": "E",
    "WEST": "W",
}

UNIT_WORDS = {"APT", "UNIT", "STE", "SUITE", "#"}


def clean_text(value: Any) -> str:
    if pd.isna(value) or value is None:
        return ""
    return str(value).strip()


def normalize_zip(value: Any) -> str:
    text = clean_text(value)
    digits = re.sub(r"\D", "", text)
    return digits[:5]


def _tokenize_address(address: str) -> list[str]:
    text = re.sub(r"[^\w\s#/-]", " ", address.upper())
    text = re.sub(r"\s+", " ", text).strip()
    if not text:
        return []

    try:
        tagged, _ = usaddress.tag(text)
        ordered_parts = [
            tagged.get("AddressNumber", ""),
            tagged.get("StreetNamePreDirectional", ""),
            tagged.get("StreetName", ""),
            tagged.get("StreetNamePostType", ""),
            tagged.get("StreetNamePostDirectional", ""),
        ]
        normalized = " ".join(part for part in ordered_parts if part).strip()
        if normalized:
            text = normalized.upper()
    except usaddress.RepeatedLabelError:
        pass

    tokens = text.split()
    trimmed: list[str] = []
    for token in tokens:
        if token in UNIT_WORDS:
            break
        trimmed.append(token)
    return trimmed


def normalize_address(address: Any) -> str:
    tokens = _tokenize_address(clean_text(address))
    normalized_tokens: list[str] = []
    for token in tokens:
        token = DIR_REPLACEMENTS.get(token, token)
        token = SUFFIX_REPLACEMENTS.get(token, token)
        normalized_tokens.append(token)
    return " ".join(normalized_tokens)


def build_property_key(address: Any, zip_code: Any) -> str:
    normalized_address = normalize_address(address)
    normalized_zip = normalize_zip(zip_code)
    if not normalized_address:
        return ""
    return f"{normalized_address}|{normalized_zip}"
