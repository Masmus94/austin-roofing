# Roofing Lead Engine v0.1

Local Python ETL for generating an Austin-first ranked roofing prospect CSV from TCAD property records and Austin permit history.

## Goal

Produce:

`data/exports/roofing_leads.csv`

The first pass is intentionally narrow:

- Travis County properties
- Austin situs addresses only
- Residential-like properties only
- Lead ranking based on property age, permit history, and roof-permit gap

## Project Layout

```text
roofing-lead-engine/
  .env
  .env.example
  requirements.txt
  README.md

  data/
    raw/
      tcad_properties.csv
      tcad_improvements.csv
      austin_permits.csv

    processed/
      property_master.csv
      permit_raw_clean.csv
      permit_summary.csv
      joined_properties.csv

    exports/
      roofing_leads.csv

  src/
    config.py
    address_utils.py
    fetch_austin_permits.py
    clean_property_records.py
    summarize_permits.py
    join_properties.py
    score_leads.py
    run_pipeline.py
```

## Setup

Windows PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

## Inputs

Put the TCAD bulk files here before running the pipeline:

- `data/raw/tcad_properties.csv`
- `data/raw/tcad_improvements.csv`

The permit pull is fetched automatically into:

- `data/raw/austin_permits.csv`

## Run

```powershell
python src/run_pipeline.py
```

## Assumptions

- TCAD column names vary by export, so the property cleaner uses alias matching plus fuzzy fallback.
- Address matching is exact on a normalized `property_key` in v0.1.
- Permit matching prefers `permit_location`, then falls back to `original_address1`.
- `tcad_id` is preserved from permits but not treated as the primary join key yet.
- Missing permit history is meaningful and raises the lead score when the property is old enough.

## Outputs

Main deliverable:

- `data/exports/roofing_leads.csv`

Intermediate outputs:

- `data/processed/property_master.csv`
- `data/processed/permit_raw_clean.csv`
- `data/processed/permit_summary.csv`
- `data/processed/joined_properties.csv`

## Quality Checks

The pipeline prints:

- Total Austin residential properties
- Properties with matched permit history
- Properties with no permit history
- Properties with roof permit history
- Tier A leads
- Tier B leads

## Next Steps

- Improve matching with `tcad_id` and fuzzy fallbacks
- Expand to Williamson and Hays County
- Add GIS boundary filtering
- Add deduping and neighborhood clustering
