# Contributing

Thanks for helping. Clinical accuracy matters more than speed here.

## Before opening an issue

- **Data errors** are the highest priority: include the page, indicator, country, year or reporting period, and a link to the authoritative source.
- For a proposed feature or a new connector, describe the user need, source availability, licence, update cadence, and how missing or delayed data will be represented.
- Check existing issues and pull requests first. For substantial changes, discuss the approach with maintainers before investing in implementation.

## Data integrity and clinical safety

- **New data source**: add an ETL module under `backend/etl/`, record the licence in `backend/app/licenses.py` (set `verified: false` until you have read the provider's terms), and keep `data_quality` honest (reported / estimated / modeled).
- Never present modeled or synthetic numbers as reported counts. Synthetic fixtures and demo data must remain clearly identified.
- Preserve provenance: source name, indicator, period, retrieval time, licence and relevant transformation notes should remain traceable.
- Do not silently substitute a different indicator, country, period, or unit when a source is unavailable. Prefer an explicit no-data state.
- Forecasts and surveillance signals are decision-support signals, not diagnoses or official declarations. Do not introduce language that implies otherwise.
- Translations of medical text must be reviewed by a clinician fluent in the language.

## Development and validation

Run the checks relevant to your change before requesting review:

```bash
# Backend
cd backend
pytest

# Frontend (from the repository root)
cd frontend
npx tsc --noEmit
npm run build
```

For database changes, also run the backend tests against an empty, disposable PostgreSQL database:

```bash
cd backend
TEST_DATABASE_URL=postgresql://... pytest
```

Never point tests or migrations at production data. Add or update tests for changed behavior, especially empty-data, stale-data, invalid-source and bilingual RTL/LTR cases.

## Pull request checklist

Please include:

- A concise explanation of the user-facing problem and the change.
- The affected pages, API routes, ETL jobs or database models.
- Tests and commands run, with results; disclose anything not tested.
- Screenshots for visible UI changes, in both Persian and English when relevant.
- Data-source links and licence status for new indicators or feeds.
- Any migration, environment-variable or deployment notes.

Keep pull requests focused and avoid bundling unrelated formatting or refactors. Do not include credentials, personal data, production exports or secrets in commits, screenshots, logs or test fixtures.

## Review expectations

- Be respectful and respond to review feedback in the existing pull request.
- A passing CI run is required, but it does not replace review of data provenance, clinical wording or source licensing.
- Maintainers may request changes or decline a contribution that cannot be validated safely.
