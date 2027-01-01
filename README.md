# SaralPay

Open-source payroll for small Indian firms that explains every rupee. See `SRS_SaralPay.docx` for the
requirements and [docs/phases.md](docs/phases.md) for what is built.

This is a student project in development. The statutory rules are **not yet verified** against the
gazette, so do not use it for real payroll or filing. See [docs/rules.md](docs/rules.md).

## Start SaralPay

Needs Docker Desktop, about 12 GB of disk space for Docker and 4 GB of free memory. The first start builds
Frappe and can take 15 minutes or more.

    powershell -ExecutionPolicy Bypass -File deploy\setup.ps1

Then open http://localhost:8200 and sign in. The script creates `deploy/.env` with random passwords:

| Sign in as | Password in `deploy/.env` | Can do |
| --- | --- | --- |
| `owner@example.com` | `DEMO_OWNER_PASSWORD` | Everything, including approving, paying, the bank payment list and the employee register |
| `accountant@example.com` | `DEMO_ACCOUNTANT_PASSWORD` | Employees, attendance, monthly entries, payslips, files and the other registers |
| `Administrator` | `ADMIN_PASSWORD` | Add users and roles at http://localhost:8200/desk |

The passwords are used only when the database is first created, so changing the file later does not change
them. Set `LOAD_DEMO=0` before the first start to begin without the made-up people and sign-ins.

Run the script again after changing any code. Your data is kept. From the `deploy` folder:

    docker compose stop        # stop it
    docker compose start       # start it again
    docker compose logs web    # look for errors

`docker compose down --volumes` deletes the database and everything in it.

Back up with `docker compose exec web bench --site payroll backup`. The backup stays inside Docker until you
copy it out, and bank account numbers in it can only be read with the `encryption_key` from the site's
`site_config.json`, so keep both.

SaralPay is reachable only from this computer. Before anyone else uses it, put HTTPS in front.

## Run it from the command line

Needs Python 3.12 or later, but not Docker.

    python -m venv .venv
    .venv\Scripts\pip install -e ".[dev]"
    .venv\Scripts\python -m saralpay_engine sample/october-2026.json --out output/october

The output folder must be new or empty. It gets:

- `payslips/`: one wage slip per employee. Open it in a browser and print to save a PDF.
- `epf-ecr-2026-10.txt`: for the EPFO portal
- `esic-2026-10.xls`: for the ESIC portal
- `contributions-2026-10.txt`: totals and the due date, to compare with the challans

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
- `saralpay_engine/rules/india.json`: dated rates and ceilings
- `frappe_app/`: the Frappe app: saved records, roles, locking and the calls the screens use
- `ui/`: Vue screens using Frappe UI. They calculate nothing themselves
- `deploy/`: Docker image, services and setup script
- `tests/`: cases worked by hand
- `sample/`: made-up data only. Never commit real employee data.
