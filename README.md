# SaralPay

Open-source payroll for small Indian firms that explains every rupee. See `SRS_SaralPay.docx` for the
requirements and [docs/phases.md](docs/phases.md) for what is built.

Built first for Maharashtra: EPF, ESIC, Profession Tax, the Labour Welfare Fund, income tax (TDS), final
settlement, and the State's registers and wage slip.

This is a student project in development. We checked the rules against official sources where we could, but no
accountant has, and no filing file has been tried on a portal. Do not use it for real payroll yet. See
[docs/rules.md](docs/rules.md) and [docs/security.md](docs/security.md). Accountants can help by answering the
[checklist](docs/accountant-checklist.md). To show it to someone, follow
[docs/demo.md](docs/demo.md).

## Start SaralPay

Needs Docker Desktop, about 12 GB of disk space for Docker and 4 GB of free memory. The first start builds
Frappe and can take 15 minutes or more.

    powershell -ExecutionPolicy Bypass -File deploy\setup.ps1

Then open http://localhost:8200 and sign in. The script creates `deploy/.env` with random passwords:

| Sign in as | Password in `deploy/.env` | Can do |
| --- | --- | --- |
| `owner@example.com` | `DEMO_OWNER_PASSWORD` | Everything, including approving, paying, the bank payment list, the income tax worksheet and the employee register |
| `accountant@example.com` | `DEMO_ACCOUNTANT_PASSWORD` | Employees, attendance, monthly entries, payslips, files and the other registers |
| `Administrator` | `ADMIN_PASSWORD` | Add users and roles at http://localhost:8200/desk |

The passwords are used only when the database is first created, so changing the file later does not change
them. Set `LOAD_DEMO=0` before the first start to begin without the made-up people and sign-ins.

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

Admins invite people on the **People** page, or approve those who signed up themselves. Everyone with access enters a code
sent by email each time they sign in.

To begin with, no real email is sent: every message arrives in a pretend inbox at http://localhost:8025. To send real
email, first invite an admin with a real address, then change the mail settings in `deploy/.env` as described in
`deploy/.env.example`, and run the script again. The demo's `example.com` sign-ins cannot receive real codes.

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
runs, so use it only on a demo you are happy to reset:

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
