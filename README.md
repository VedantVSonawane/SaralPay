# SaralPay

Open-source payroll for small Indian firms that explains every rupee. See `SRS_SaralPay.docx` for the
requirements and [docs/phases.md](docs/phases.md) for what is built.

Built first for Maharashtra: EPF, ESIC, Profession Tax, the Labour Welfare Fund, income tax (TDS), final
settlement, and the State's registers and wage slip.

This is a student project in development. We checked the rules against official sources where we could, but no
accountant has, and no filing file has been tried on a portal. Do not use it for real payroll yet. See
[docs/rules.md](docs/rules.md) and [docs/security.md](docs/security.md). Accountants can help by answering the
[checklist](docs/accountant-checklist.md). For a tour, follow
[docs/walkthrough.md](docs/walkthrough.md).

## Start SaralPay

Needs Docker Desktop, about 12 GB of disk space for Docker and 4 GB of free memory. The first start builds
Frappe and can take 15 minutes or more.

    powershell -ExecutionPolicy Bypass -File deploy\setup.ps1

Then open http://localhost:8200. The script creates `deploy/.env` with random passwords. To start:

1. Connect a mailbox, so that invitations and sign-in codes arrive. See [Accounts and email](#accounts-and-email).
2. Sign in as `Administrator`, with `ADMIN_PASSWORD` from `deploy/.env`.
3. On **People**, invite yourself as an admin. Use your own account from then on.
4. On **Set up**, enter your firm and add your employees.

The passwords are used only when the database is first created, so changing the file later does not change them.

To look around with made-up people instead, set `SAMPLE_DATA=1` in `deploy/.env` before the first start. That also adds two
sign-ins, `owner@example.com` (`OWNER_PASSWORD`) and `accountant@example.com` (`ACCOUNTANT_PASSWORD`).
[docs/walkthrough.md](docs/walkthrough.md) is a tour of it.

The build uses a small working folder in your temporary files. To put it on another drive, add a line such as
`BUILD_DIR=D:\SaralPay-build` to `deploy/.env`.

Run the script again after changing any code. Your data is kept. From the `deploy` folder:

    docker compose stop        # stop it
    docker compose start       # start it again
    docker compose logs web    # look for errors

`docker compose down --volumes` deletes the database and everything in it.

A backup is made every day in `BACKUP_DIR`. [docs/runbook.md](docs/runbook.md) shows how to test and restore one, and what
to do when something breaks.

### Add your employees

On **Set up**, choose **Import from Excel or CSV** and download the template. Only a name and basic pay are needed for each
person. Every mistake is shown with its row number, and nothing is saved until the whole file is right. An import adds up to
500 new people and never changes anyone already there. The file has personal details, so delete it afterwards.

### Accounts and email

Anyone can ask for an account on the sign-in page, and it opens nothing until an admin approves it on **People**. Admins can
also invite people there. Everyone with access enters a code sent by email each time they sign in. Admins can do everything.
Accountants cannot approve or pay, download the bank list or tax worksheet, open the employee register, or manage people.

Until you connect a mailbox, no real email is sent: every message goes to a test inbox at http://localhost:8025. To connect
one, such as a Gmail account with an app password, run this. It sends a test email before saving anything:

    powershell -ExecutionPolicy Bypass -File deploy\mail.ps1

`example.com` sign-ins cannot receive real codes. `Administrator` needs no code.

SaralPay is reachable only from this computer. Before anyone else uses it, follow
[docs/hosting.md](docs/hosting.md) and [docs/production.md](docs/production.md).

## Run it from the command line

Needs Python 3.12 or later, but not Docker.

    python -m venv .venv
    .venv\Scripts\pip install -e ".[dev]"
    .venv\Scripts\python -m saralpay_engine sample/december-2026.json --out output/december

The output folder must be new or empty. It gets:

- `payslips/`: one wage slip per employee. Open it in a browser and print to save a PDF.
- `epf-ecr-2026-12.txt`: for the EPFO portal
- `esic-2026-12.xls`: for the ESIC portal
- `contributions-2026-12.txt`: totals and due dates, to compare with the challans

A filing file with a problem is not written, and every problem is listed. To see that, run
`sample/september-2026.json`, where one UAN is missing.

## Test it

    .venv\Scripts\python -m pytest
    .venv\Scripts\python -m ruff check .

`tests/test_frappe.py` checks sign-in, roles and locking on a running SaralPay. It adds test people and pay
runs, so use it only on a copy started with `SAMPLE_DATA=1`:

    $env:SARALPAY_URL = "http://127.0.0.1:8200"
    .venv\Scripts\python -m pytest tests/test_frappe.py

## Layout

- `saralpay_engine/`: pure calculations, with no database or web code, so a Frappe app can call it
- `saralpay_engine/rules/`: dated rates and ceilings, national and for Maharashtra
- `frappe_app/`: the Frappe app: saved records, roles, locking and the calls the screens use
- `ui/`: Vue screens using Frappe UI. They calculate nothing themselves
- `deploy/`: Docker image, services and setup script
- `tests/`: cases worked by hand
- `sample/`: made-up data only. Never commit real employee data.
