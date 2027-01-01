"""Add many employees at once from an Excel or CSV file.

A file is checked by really adding everyone and then undoing it, so the check and the import cannot
disagree. Unless every row is right, nothing is saved.
"""

import base64
import binascii
import csv
import io
import re
import zipfile
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

import frappe
import openpyxl
from frappe import _
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

from saralpay.api import _check, _month, _state
from saralpay.payroll import year_of

MAX_BYTES = 2 * 1024 * 1024
MAX_UNPACKED = 40 * 1024 * 1024  # a small Excel file can unpack to an enormous one
MAX_ROWS = 500
EXCEL_ERRORS = {"#REF!", "#N/A", "#VALUE!", "#NAME?", "#DIV/0!", "#NUM!", "#NULL!"}

# field, heading, kind, help. The kind is text, digits (kept as typed), date, money, yes or choice.
COLUMNS = [
    ("employee_name", "Full name", "text", "Needed. As on the UAN"),
    ("basic", "Basic", "money", "Needed. Rupees a month"),
    ("da", "Dearness allowance", "money", "Rupees a month"),
    ("hra", "HRA", "money", "Rupees a month"),
    ("special", "Special allowance", "money", "Rupees a month"),
    ("designation", "Designation", "text", ""),
    ("department", "Department", "text", ""),
    ("family_name", "Father's or spouse's name", "text", ""),
    ("gender", "Gender", "choice", "Decides the Profession Tax rate in Maharashtra"),
    ("date_of_birth", "Date of birth", "date", "Day first, such as 31/12/1990"),
    ("joined_on", "Joined on", "date", "Day first"),
    ("left_on", "Last working day", "date", "Only if they have left or given notice. Day first"),
    ("uan", "UAN", "digits", "12 digits"),
    ("esic_number", "ESIC number", "digits", "10 digits"),
    ("bank_account", "Bank account number", "digits", "Type it as text, so that zeros at the start stay"),
    ("ifsc", "IFSC", "text", "11 characters, such as ABCD0123456"),
    ("bank_name", "Bank name", "text", ""),
    ("pan", "PAN", "text", "Needed if income tax is deducted"),
    ("aadhaar", "Aadhaar number", "digits", "Optional. 12 digits"),
    ("mobile", "Mobile number", "digits", ""),
    ("epf_member", "EPF member", "yes", "Yes or No. Empty means Yes"),
    ("eps_member", "Pension (EPS) member", "yes", "Yes or No. Empty means Yes"),
    ("epf_on_actual_wages", "EPF on full wages", "yes", "Yes to contribute above the ceiling. Empty means No"),
    ("esic_covered_at_period_start", "Covered by ESIC on the last 1 April or 1 October", "choice", ""),
    ("has_disability", "Person with disability", "yes", "Empty means No"),
    ("pt_exempt", "Exempt from Profession Tax", "yes", "Empty means No"),
    ("lwf_excluded", "Not in the Labour Welfare Fund", "yes", "Empty means No"),
    ("advance_outstanding", "Advance outstanding", "money", "Rupees still to recover"),
    ("advance_instalment", "Monthly instalment", "money", "Needed if there is an advance"),
    ("old_regime", "Old income tax regime", "yes", "Yes only if they opted out of the default. Empty means No"),
    ("tax_claims", "Exemptions and deductions accepted", "money", "Old regime only. For this tax year"),
    ("outside_salary", "Taxable pay this tax year not in SaralPay", "money", "From 1 April until you start"),
    ("outside_tds", "Income tax deducted from that pay", "money", ""),
    ("other_income", "Other income declared", "money", ""),
    ("other_tds", "Tax deducted from other income", "money", ""),
    ("category", "Skill category", "choice", ""),
    ("employment_type", "Type of employment", "choice", ""),
    ("nationality", "Nationality", "text", ""),
    ("education", "Education level", "text", ""),
    ("present_address", "Present address", "text", ""),
    ("permanent_address", "Permanent address", "text", ""),
    ("nominee", "Nominee", "text", ""),
    ("remarks", "Remarks", "text", ""),
]  # fmt: skip
TAX = {"old_regime", "tax_claims", "outside_salary", "outside_tds", "other_income", "other_tds"}
HEADING = {field: heading for field, heading, _kind, _help in COLUMNS}
ALSO_CALLED = {
    "employee_name": ("name", "employee name", "employee"),
    "basic": ("basic pay", "basic salary"),
    "da": ("da",),
    "hra": ("house rent allowance",),
    "date_of_birth": ("dob", "birth date"),
    "joined_on": ("doj", "date of joining", "joining date"),
    "left_on": ("date of leaving", "date of exit"),
    "uan": ("uan number", "uan no"),
    "esic_number": ("esic no", "esi number", "ip number", "esic"),
    "bank_account": ("account number", "bank account", "bank account no", "account no"),
    "ifsc": ("ifsc code",),
    "pan": ("pan number", "pan no"),
    "aadhaar": ("aadhaar", "aadhar", "aadhar number", "aadhaar no"),
    "mobile": ("mobile", "phone", "mobile no"),
    "family_name": ("father's name", "father or spouse name", "father's/spouse's name"),
}
LENGTHS = {"uan": 12, "esic_number": 10}
DATE_STYLES = ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d", "%d %b %Y", "%d-%b-%Y", "%d %B %Y", "%d-%B-%Y")


def _plain(heading) -> str:
    return re.sub(r"[^a-z0-9]", "", str(heading or "").lower())


FIELDS = {
    _plain(name): field
    for field, heading, _kind, _help in COLUMNS
    for name in (field, heading, *ALSO_CALLED.get(field, ()))
}
KINDS = {field: kind for field, _heading, kind, _help in COLUMNS}


def _options(field: str) -> list[str]:
    options = frappe.get_meta("SaralPay Employee").get_field(field).options or ""
    return [option for option in options.split("\n") if option]


# ---- Reading the file


def _read(name: str, content: str) -> list[tuple[int, list]]:
    """The filled rows, each with its row number in the file."""
    try:
        data = base64.b64decode(content, validate=True)
    except (binascii.Error, ValueError):
        frappe.throw(_("The file did not arrive whole. Choose it again."))
    if len(data) > MAX_BYTES:
        frappe.throw(_("The file is larger than 2 MB. Keep only the employee list in it."))
    if name.lower().endswith(".xlsx"):
        rows = _read_excel(data)
    elif name.lower().endswith(".csv"):
        rows = _read_csv(data)
    else:
        frappe.throw(_("Choose an Excel (.xlsx) or CSV file. Save an older .xls file as .xlsx first."))
    return [
        (n, row) for n, row in enumerate(rows, 1) if any(str(c if c is not None else "").strip() for c in row)
    ]


def _read_excel(data: bytes) -> list[list]:
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as parts:
            if sum(part.file_size for part in parts.infolist()) > MAX_UNPACKED:
                frappe.throw(_("The Excel file is too large. Copy the employee list into a new file."))
        values, typed = (openpyxl.load_workbook(io.BytesIO(data), data_only=v) for v in (True, False))
    except frappe.ValidationError:
        raise
    except Exception:  # noqa: BLE001  a damaged or locked file can fail in many ways
        frappe.throw(_("This Excel file cannot be read. If it has a password, remove it and try again."))
    sheet = "Employees" if "Employees" in values.sheetnames else values.sheetnames[0]
    limit = {"max_row": min(values[sheet].max_row, MAX_ROWS * 4), "max_col": 100}
    return [
        # A formula without a saved answer would otherwise look like an empty cell
        [
            "#VALUE!" if v is None and str(t or "").startswith("=") else v
            for v, t in zip(row, raw, strict=True)
        ]
        for row, raw in zip(
            values[sheet].iter_rows(values_only=True, **limit),
            typed[sheet].iter_rows(values_only=True, **limit),
            strict=True,
        )
    ]


def _read_csv(data: bytes) -> list[list]:
    if b"\0" in data and not data.startswith((b"\xff\xfe", b"\xfe\xff")):
        frappe.throw(_("This is not a CSV file."))
    for encoding in ("utf-16",) if data.startswith((b"\xff\xfe", b"\xfe\xff")) else ("utf-8-sig", "cp1252"):
        try:
            text = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        frappe.throw(_("This CSV file cannot be read. Save it again as CSV UTF-8."))
    first = text.lstrip().split("\n", 1)[0]
    try:
        return list(csv.reader(io.StringIO(text), delimiter=max(",;\t", key=first.count)))
    except csv.Error:
        frappe.throw(_("This CSV file cannot be read. Save it again as CSV UTF-8."))


# ---- Understanding each cell


def _value(field: str, cell):
    """The cell as SaralPay stores it. Raises ValueError with what to fix."""
    kind = KINDS[field]
    text = re.sub(r"\s+", " ", str(cell)).strip()
    if text in EXCEL_ERRORS:
        raise ValueError(_("has an Excel error. Replace the formula with its value"))
    if kind == "date":
        return _date(cell, text)
    if kind == "money":
        return _money(cell, text)
    if kind == "digits":
        return _digits(field, cell, text)
    if kind == "yes":
        answer = {"yes": 1, "y": 1, "true": 1, "1": 1, "no": 0, "n": 0, "false": 0, "0": 0}.get(text.lower())
        if answer is None:
            raise ValueError(_("must be Yes or No"))
        return answer
    if kind == "choice":
        options = {_plain(o): o for o in _options(field)}
        short = {"f": "female", "m": "male"}.get(text.lower()) if field == "gender" else None
        if (short or _plain(text)) not in options:
            raise ValueError(_("must be one of: {0}").format(", ".join(options.values())))
        return options[short or _plain(text)]
    if isinstance(cell, datetime | date):
        raise ValueError(_("is a date. Type it as text"))  # noqa: TRY004  shown to the user
    return text


def _date(cell, text: str) -> str:
    found = cell.date() if isinstance(cell, datetime) else cell if isinstance(cell, date) else None
    for style in DATE_STYLES if found is None else ():
        try:
            found = datetime.strptime(text, style).date()
            break
        except ValueError:
            continue
    if not found:
        raise ValueError(_("must be a date with the day first and a four-digit year, such as 31/12/1990"))
    if not 1900 <= found.year <= 2100:
        raise ValueError(_("has the year {0}").format(found.year))
    return found.isoformat()


def _money(cell, text: str) -> float:
    if isinstance(cell, datetime | date | bool):
        raise ValueError(_("must be an amount in rupees"))  # noqa: TRY004
    try:
        amount = Decimal(re.sub(r"^(₹|rs\.?|inr)|[,\s]|/-$", "", text, flags=re.IGNORECASE))
    except InvalidOperation:
        raise ValueError(_("must be an amount in rupees")) from None
    if not amount.is_finite() or amount < 0:
        raise ValueError(_("must be zero or more"))
    if amount >= 10**9:
        raise ValueError(_("is too large"))
    return float(round(amount, 2))


def _digits(field: str, cell, text: str) -> str:
    if isinstance(cell, float) and cell.is_integer():
        text = str(int(cell))
    if isinstance(cell, int | float) and abs(cell) >= 10**15:
        raise ValueError(
            _("is too long for an Excel number, so its last digits are lost. Type it again as text")
        )
    if re.fullmatch(r"[\d.]+E\+?\d+", text, re.IGNORECASE):
        raise ValueError(_("was shortened by Excel, so digits are lost. Type it again as text"))
    text = re.sub(r"[\s-]", "", text)
    if field in LENGTHS and not re.fullmatch(rf"[0-9]{{{LENGTHS[field]}}}", text):
        raise ValueError(_("must have {0} digits").format(LENGTHS[field]))
    return text


# ---- Checking and adding


def _headings(row: list) -> tuple[dict[int, str], list[str]]:
    fields, ignored = {}, []
    for position, heading in enumerate(row):
        field = FIELDS.get(_plain(heading))
        if not field:
            if str(heading or "").strip():
                ignored.append(str(heading).strip()[:60])
        elif field in fields.values():
            frappe.throw(_("Two columns are both for {0}. Delete one of them.").format(HEADING[field]))
        else:
            fields[position] = field
    missing = [HEADING[f] for f in ("employee_name", "basic") if f not in fields.values()]
    if missing:
        frappe.throw(
            _("The first row must have headings. Missing: {0}. The template has them all.").format(
                ", ".join(missing)
            )
        )
    return fields, ignored


def _same(a: dict, b: dict) -> bool:
    """The same UAN or ESIC number, or the same name with nothing that tells the two apart."""
    if any(a.get(f) and a.get(f) == b.get(f) for f in LENGTHS):
        return True
    if _plain(a["employee_name"]) != _plain(b["employee_name"]) or not _plain(a["employee_name"]):
        return False
    return not any(
        a.get(f) and b.get(f) and str(a[f]) != str(b[f]) for f in (*LENGTHS, "date_of_birth", "joined_on")
    )


def _employee(values: dict, year: str):
    doc = frappe.new_doc("SaralPay Employee")
    doc.update(values)
    if TAX & set(values):
        doc.tax_year = year
    return doc


def _add(doc) -> str:
    """Add one person. Returns what is wrong, if anything."""
    try:
        doc.insert()
    except frappe.ValidationError as problem:
        frappe.clear_messages()
        return frappe.utils.strip_html(str(problem))
    return ""


def _run(name: str, content: str, month: str) -> dict:
    """Read the file and add everyone in it. The caller saves or undoes that."""
    rows = _read(name, content)
    if not rows:
        frappe.throw(_("The file is empty."))
    fields, ignored = _headings(rows[0][1])
    people = rows[1:]
    if not people:
        frappe.throw(_("There are no employees under the headings."))
    if len(people) > MAX_ROWS:
        frappe.throw(_("The file has more than {0} employees. Split it.").format(MAX_ROWS))
    existing = frappe.get_all(
        "SaralPay Employee",
        fields=["name", "employee_name", "uan", "esic_number", "date_of_birth", "joined_on"],
    )
    earlier, answers, accounts = [], [], {}
    for number, cells in people:
        values, problems, notes = {}, [], []
        for position, field in fields.items():
            cell = cells[position] if position < len(cells) else None
            if cell is None or not str(cell).strip():
                continue
            try:
                values[field] = _value(field, cell)
            except ValueError as problem:
                problems.append(f"{HEADING[field]} {problem}.")
            if field == "bank_account" and isinstance(cell, int | float) and field in values:
                notes.append(
                    _(
                        "The bank account number is not typed as text. Check that no zeros at the start are lost."
                    )
                )
        person = {"employee_name": "", **values}
        for field in ("employee_name", "basic"):
            if field not in values and not any(p.startswith(HEADING[field]) for p in problems):
                problems.append(_("{0} is missing.").format(HEADING[field]))
        if values.get("basic") == 0:
            problems.append(_("Basic must be above zero."))
        if twin := next((e for e in existing if _same(person, e)), None):
            problems.append(
                _(
                    "Already in SaralPay as {0}. If this is someone else, add their UAN or date of birth."
                ).format(twin.employee_name)
            )
        elif twin := next((e for e in earlier if _same(person, e)), None):
            problems.append(
                _(
                    "The same person as row {0}. If this is someone else, add their UAN or date of birth."
                ).format(twin["row"])
            )
        if account := values.get("bank_account"):
            if account in accounts:
                notes.append(_("Same bank account as row {0}.").format(accounts[account]))
            accounts.setdefault(account, number)
        earlier.append({**person, "row": number})
        doc = _employee(values, year_of(month))
        problems += doc.problems()
        if not problems and (problem := _add(doc)):
            problems.append(problem)
        answers.append(
            {
                "row": number,
                "name": person["employee_name"],
                "designation": values.get("designation", ""),
                "joined_on": values.get("joined_on", ""),
                "pay": sum(values.get(f, 0) for f in ("basic", "da", "hra", "special")),
                "problems": problems,
                "notes": notes,
            }
        )
    return {"rows": answers, "ignored": ignored, "wrong": sum(bool(a["problems"]) for a in answers)}


@frappe.whitelist(methods=["POST"])
def check(name: str, content: str, month: str) -> dict:
    """What would be added, and everything wrong with the file. Saves nothing."""
    _check()
    try:
        return _run(name, content, _month(month))
    finally:
        frappe.db.rollback()


@frappe.whitelist(methods=["POST"])
def save(name: str, content: str, month: str) -> dict:
    """Add everyone, or nobody if anything is wrong."""
    _check()
    answer = _run(name, content, _month(month))
    if answer["wrong"]:
        frappe.throw(_("Nobody was added, because the file has mistakes. Check it again."))  # also undoes it
    return _state(month)


@frappe.whitelist(methods=["GET"])
def template():
    """An empty Excel file with every heading, and a sheet that explains them."""
    _check()
    book = openpyxl.Workbook()
    sheet, guide = book.active, book.create_sheet("Help")
    sheet.title = "Employees"
    sheet.freeze_panes = "B2"
    guide.append(["Column", "What to enter"])
    for index, (field, heading, kind, text) in enumerate(COLUMNS, 1):
        letter = get_column_letter(index)
        sheet.cell(1, index, heading).font = Font(bold=True)
        sheet.column_dimensions[letter].width = max(len(heading) + 3, 14)
        options = ["Yes", "No"] if kind == "yes" else _options(field) if kind == "choice" else []
        guide.append([heading, text or (", ".join(options) if options else "Optional")])
        if options:
            rule = DataValidation(type="list", formula1=f'"{",".join(options)}"', allow_blank=True)
            sheet.add_data_validation(rule)
            rule.add(f"{letter}2:{letter}{MAX_ROWS + 1}")
        style = {"digits": "@", "date": "dd/mm/yyyy"}.get(kind) or ("@" if field in ("pan", "ifsc") else None)
        for row in range(2, MAX_ROWS + 2) if style else ():
            sheet.cell(row, index).number_format = style
    for cell in guide[1]:
        cell.font = Font(bold=True)
    guide.column_dimensions["A"].width, guide.column_dimensions["B"].width = 50, 80
    content = io.BytesIO()
    book.save(content)
    frappe.local.response.update(
        {"type": "download", "filename": "saralpay-employees.xlsx", "filecontent": content.getvalue()}
    )
