# SaralPay

[![Checks](https://github.com/VedantVSonawane/SaralPay/actions/workflows/checks.yml/badge.svg?branch=main)](https://github.com/VedantVSonawane/SaralPay/actions/workflows/checks.yml)
[![Licence: MIT](https://img.shields.io/badge/licence-MIT-blue.svg)](LICENSE)

**Payroll for small Indian firms that explains every rupee.** Select any amount on a pay run to see how it was worked out,
and which dated rule it came from. Built first for Maharashtra.

![Dashboard with the month's totals, and what to pay the government by when](docs/images/dashboard.png)

| Every amount explains itself | Payslips |
| --- | --- |
| ![Pay run showing the working behind one amount](docs/images/explain.png) | ![Payslips, one card per employee](docs/images/payslips.png) |
| **Import that lists every mistake** | **Dark mode** |
| ![Import showing mistakes by row](docs/images/import.png) | ![Set up page in dark mode](docs/images/dark.png) |

All the people and amounts shown are made up.

## What it does

- **Works out pay:** EPF, ESIC, Profession Tax, Labour Welfare Fund, income tax (TDS) under both regimes, overtime, bonus and
  final settlement with gratuity
- **Keeps the law dated:** rates and ceilings are stored with the day they start, so an old month keeps its old rules
- **Prepares the paperwork:** wage slips, the EPF and ESIC upload files, a bank payment list, registers and due dates
- **Controls changes:** a pay run goes from draft to approved to paid, is locked after approval, and every change is recorded
- **Protects accounts:** admin and accountant roles, sign-up with approval, and a code by email at each sign-in
- **Imports employees** from Excel or CSV, and saves nothing until the whole file is right

## How it is built

| Part | Made with | Job |
| --- | --- | --- |
| [`saralpay_engine/`](saralpay_engine) | Python | All the calculations. No database or web code, so it is easy to test |
| [`frappe_app/`](frappe_app) | Frappe, MariaDB, Redis | Saved records, roles, locking, email and the calls the screens use |
| [`ui/`](ui) | Vue 3, Tailwind CSS | The screens. They calculate nothing themselves |
| [`deploy/`](deploy) | Docker, Caddy | One-command setup on Windows, or on a Linux server with HTTPS |

About 200 automated tests include cases worked out by hand. On every pull request, GitHub runs them, builds the whole app,
makes a backup and restores it.

## Try it

Needs Windows, Docker Desktop, about 12 GB of disk space and 4 GB of free memory. The first start can take 15 minutes or
more.

    git clone https://github.com/VedantVSonawane/SaralPay
    cd SaralPay
    powershell -ExecutionPolicy Bypass -File deploy\setup.ps1

Then open http://localhost:8200. [Setup](docs/setup.md) explains how to sign in, load made-up people and connect a mailbox.
The [walkthrough](docs/walkthrough.md) is a short tour.

To try only the calculations, with Python 3.12 or later and no Docker:

    pip install -e .
    python -m saralpay_engine sample/december-2026.json --out output/december

## Before using it for real pay

The planned features are built, but SaralPay has not been used by a real firm. We checked the rules against official sources
where we could. No accountant has confirmed them, and the EPF and ESIC files have not been tried on the portals.
[What is left](docs/production.md) has the full list. Accountants can help with the [checklist](docs/accountant-checklist.md).

## More

[Rules and sources](docs/rules.md) · [Security](docs/security.md) · [Hosting](docs/hosting.md) ·
[When things break](docs/runbook.md) · [What was built when](docs/phases.md) · [Requirements (SRS)](SRS_SaralPay.docx)

Use made-up data only in this repository. [MIT licence](LICENSE).
