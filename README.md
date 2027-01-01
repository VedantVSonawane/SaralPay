# SaralPay

Open-source payroll for small Indian firms that explains every rupee. See `SRS_SaralPay.docx` for the
requirements and [docs/phases.md](docs/phases.md) for what is built.

This is a student project in development. The statutory rules are **not yet verified** against the
gazette, so do not use it for real payroll or filing. See [docs/rules.md](docs/rules.md).

## Run it

Needs Python 3.12 or later. The engine has no other dependencies.

    python -m saralpay_engine sample/september-2026.json

## Test it

    python -m venv .venv
    .venv\Scripts\pip install -e ".[dev]"
    .venv\Scripts\python -m pytest
    .venv\Scripts\python -m ruff check .

## Layout

- `saralpay_engine/`: pure calculations, with no database or web code, so a Frappe app can call it
- `saralpay_engine/rules/india.json`: dated rates and ceilings
- `tests/`: cases worked by hand
- `sample/`: made-up data only. Never commit real employee data.
