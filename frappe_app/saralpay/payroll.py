"""Turn saved records into the payroll engine's input. All arithmetic stays in the engine."""

import json
from datetime import date
from decimal import Decimal

import frappe
from frappe import _
from frappe.utils import add_days, add_months, get_first_day, get_last_day, getdate
from frappe.utils.password import decrypt, encrypt, get_decrypted_password

from saralpay_engine.attendance import parse_month, summarise
from saralpay_engine.bank import BankAccount, BankList, bank_list
from saralpay_engine.filing import ESIC_LEAVING_REASONS
from saralpay_engine.models import Period
from saralpay_engine.payload import parse_json, run_from_dict, run_to_dict
from saralpay_engine.tax import tax_year, tax_year_name


def text(value) -> str:
    """The database returns floats, which the engine refuses. str() gives the exact stored decimal."""
    number = Decimal(str(value or 0)).quantize(Decimal("0.01")).normalize()
    return f"{number:f}"


def salary(record) -> list[dict]:
    items = [
        {"name": "Basic", "amount": text(record.basic), "treatment": "wages", "head": "basic"},
        {"name": "Dearness allowance", "amount": text(record.da), "treatment": "wages", "head": "da"},
        {"name": "HRA", "amount": text(record.hra), "treatment": "excluded"},
        {"name": "Special allowance", "amount": text(record.special), "treatment": "wages"},
    ]
    return [item for item in items if item.get("head") == "basic" or item["amount"] != "0"]


def firm_payload() -> dict:
    firm = frappe.get_cached_doc("SaralPay Settings")
    return {
        "name": firm.firm_name or "Firm name not entered",
        "address": firm.address or "",
        "headcount": firm.headcount or 0,
        "epf_registered": bool(firm.epf_registered),
        "esic_registered": bool(firm.esic_registered),
        "epf_rate": "0.10" if firm.epf_rate == "10" else "0.12",
        "state": firm.state or "",
        "pt_registered": bool(firm.pt_registered),
        "lwf_registered": bool(firm.lwf_registered),
        "deduct_tds": bool(firm.deduct_tds),
        "gratuity_applies": bool(firm.gratuity_applies),
    }


def period(month: str) -> dict:
    year, number = month.split("-")
    return {"year": int(year), "month": int(number)}


def employees_in(month: str) -> list:
    """Everyone in service for at least one day of the month."""
    first = getdate(f"{month}-01")
    return [
        person
        for person in frappe.get_all("SaralPay Employee", fields=["*"], order_by="name")
        if (not person.joined_on or getdate(person.joined_on) <= get_last_day(first))
        and (not person.left_on or getdate(person.left_on) >= get_first_day(first))
    ]


def esic_leavers(month: str) -> list:
    """People whose last day was in the month before. ESIC must be told once, in this month's file."""
    if not frappe.get_cached_doc("SaralPay Settings").esic_registered:
        return []
    last = add_days(getdate(f"{month}-01"), -1)
    covered = None  # not known unless last month's pay run is approved
    previous = frappe.db.get_value("SaralPay Pay Run", f"{last:%Y-%m}", ["status", "result"], as_dict=True)
    if previous and previous.status != "Draft":
        covered = json.loads(previous.result).get("esic_covered")
    return [
        person
        for person in frappe.get_all(
            "SaralPay Employee",
            filters={"left_on": ("between", [get_first_day(last), last])},
            fields=["*"],
            order_by="name",
        )
        if (person.esic_number if covered is None else person.name in covered)
    ]


def _leaver(person) -> dict:
    codes = {label: code for code, label in ESIC_LEAVING_REASONS.items()}
    return {
        "name": person.employee_name,
        "esic_number": person.esic_number or "",
        "reason": codes.get(person.esic_leaving_reason, 0),
        "last_day": str(person.left_on),
    }


def _employee(person) -> dict:
    return {
        "id": person.name,
        "name": person.employee_name,
        "salary": salary(person),
        "date_of_birth": str(person.date_of_birth) if person.date_of_birth else None,
        "joined_on": str(person.joined_on) if person.joined_on else None,
        "left_on": str(person.left_on) if person.left_on else None,
        "uan": person.uan or "",
        "esic_number": person.esic_number or "",
        "father_or_spouse_name": person.family_name or "",
        "designation": person.designation or "",
        "department": person.department or "",
        # Never the full number: this copy is kept with the approved pay run.
        "bank_account": f"XXXX{person.bank_last4}" if person.bank_last4 else "",
        "gender": person.gender or "",
        "pt_exempt": bool(person.pt_exempt),
        "lwf_excluded": bool(person.lwf_excluded),
        "epf_member": bool(person.epf_member),
        "eps_member": bool(person.eps_member),
        "epf_on_actual_wages": bool(person.epf_on_actual_wages),
        "has_disability": bool(person.has_disability),
        "esic_covered_at_period_start": {"Yes": True, "No": False}.get(person.esic_covered_at_period_start),
    }


TAX_FIELDS = ("old_regime", "tax_claims", "outside_salary", "outside_tds", "other_income", "other_tds")


def year_of(month: str) -> str:
    return tax_year_name(Period(**period(month)))


def locked_pay(result: dict, snapshot: dict) -> dict[str, dict]:
    """Each person's taxable pay, income tax and Profession Tax in an approved or paid month."""
    months, found = snapshot["months"], {}
    for slip in result["payslips"]:
        extras = months.get(slip["id"], {}).get("extras", ())
        claims = sum((Decimal(x["amount"]) for x in extras if x["treatment"] == "outside"), Decimal(0))

        def deducted(code, lines=slip["deductions"]):
            return sum((Decimal(x["amount"]) for x in lines if x["code"] == code), Decimal(0))

        found[slip["id"]] = {
            "name": slip["name"],
            "pay": Decimal(slip["gross"]) - claims - Decimal(slip.get("settlement", {}).get("tax_free", 0)),
            "paid_on": slip.get("settlement", {}).get("paid_on"),
            "tax": deducted("TDS"),
            "profession_tax": deducted("PT"),
        }
    return found


def tax_history(month: str) -> dict[str, dict[str, dict]]:
    """Approved and paid months of the same tax year before this one."""
    first = tax_year(Period(**period(month)))[0]
    runs = frappe.get_all(
        "SaralPay Pay Run",
        filters=[["month", ">=", f"{first:%Y-%m}"], ["month", "<", month], ["status", "!=", "Draft"]],
        fields=["month", "result", "snapshot"],
    )
    return {run.month: locked_pay(json.loads(run.result), json.loads(run.snapshot)) for run in runs}


def _tax(person, month: str, earlier: dict | None, last_month_open: bool) -> dict:
    if earlier is None:
        return {}
    mine = [people[person.name] for people in earlier.values() if person.name in people]
    details = {
        "has_pan": bool(person.pan_last4),
        "earlier_pay": str(sum((x["pay"] for x in mine), Decimal(0))),
        "earlier_tax": str(sum((x["tax"] for x in mine), Decimal(0))),
        "earlier_profession_tax": str(sum((x["profession_tax"] for x in mine), Decimal(0))),
    }
    if person.tax_year == year_of(month):
        details |= {
            "old_regime": bool(person.old_regime),
            "claims": text(person.tax_claims),
            "outside_pay": text(person.outside_salary),
            "outside_tax": text(person.outside_tds),
            "other_income": text(person.other_income),
            "other_tax": text(person.other_tds),
        }
    when = Period(**period(month))
    start = max(tax_year(when)[0], getdate(person.joined_on) if person.joined_on else date.min)
    if details.get("outside_pay", "0") == "0":
        worked = (when.year - start.year) * 12 + when.month - start.month
        details["missing_months"] = max(0, worked - len(mine))
    elif last_month_open and start < when.start:
        # Their pay from elsewhere covers the other months without a pay run
        details["missing_months"] = 1
    return details


def _month(person, entry, tax: dict, month: str) -> dict:
    extras = [
        {"name": "Statutory bonus", "amount": text(entry.get("bonus")), "treatment": "excluded"},
        {"name": "Arrears", "amount": text(entry.get("arrears")), "treatment": "wages"},
        {"name": "Reimbursement", "amount": text(entry.get("reimbursement")), "treatment": "outside"},
    ]
    advances = []
    if text(person.advance_outstanding) != "0":
        advances = [
            {
                "name": "Advance recovery",
                "outstanding": text(person.advance_outstanding),
                "instalment": text(person.advance_instalment),
            }
        ]
    reason = entry.get("esic_zero_days_reason")
    settlement = None
    if person.left_on and str(person.left_on).startswith(month):
        settlement = {
            "reason": entry.get("leaving_reason") or "",
            "leave_days": text(entry.get("leave_days")),
            "paid_amount": text(entry.get("settled_amount")),
            "paid_on": str(getdate(entry.get("settled_on"))) if entry.get("settled_on") else None,
        }
    return {
        "unpaid_days": text(entry.get("unpaid_days")),
        "overtime_hours": text(entry.get("overtime_hours")),
        "extras": [x for x in extras if x["amount"] != "0"],
        "advances": advances,
        "esic_zero_days_reason": int(reason) if reason else None,
        "tax": tax,
        "settlement": settlement,
    }


def run_payload(pay_run) -> dict:
    people = employees_in(pay_run.month)
    entries = {row.employee: row for row in pay_run.entries}
    earlier = tax_history(pay_run.month) if frappe.get_cached_doc("SaralPay Settings").deduct_tds else None
    last_month = str(add_months(getdate(f"{pay_run.month}-01"), -1))[:7]
    last_month_open = frappe.db.get_value("SaralPay Pay Run", last_month, "status") == "Draft"
    return {
        "firm": firm_payload(),
        "period": period(pay_run.month),
        "employees": [_employee(p) for p in people],
        "months": {
            p.name: _month(
                p, entries.get(p.name) or {}, _tax(p, pay_run.month, earlier, last_month_open), pay_run.month
            )
            for p in people
        },
        "esic_leavers": [_leaver(p) for p in esic_leavers(pay_run.month)],
    }


def build_run(payload: dict):
    try:
        return run_from_dict(parse_json(json.dumps(payload)))
    except ValueError as error:
        frappe.throw(_(str(error)))


def calculate(payload: dict) -> dict:
    return run_to_dict(build_run(payload))


def approved_run(pay_run):
    """Rebuild an approved payroll from its locked copy, and refuse if the amounts have changed."""
    if pay_run.status == "Draft":
        run = build_run(run_payload(pay_run))
        return run
    run = build_run(json.loads(pay_run.snapshot))
    now, then = run_to_dict(run), json.loads(pay_run.result)
    if any(now[key] != then[key] for key in ("payslips", "firm_charges", "totals")):
        frappe.throw(
            _(
                "The calculation rules have changed since this pay run was approved, so files were not created."
            )
        )
    return run


def _accounts(employees: list[str]) -> dict[str, dict]:
    """One query for everyone, because one for each person is slow in a large firm."""
    if not employees:
        return {}
    codes = dict(
        frappe.get_all("SaralPay Employee", {"name": ("in", employees)}, ["name", "ifsc"], as_list=True)
    )
    stored = dict(
        frappe.db.sql(
            """select name, password from `__Auth`
            where doctype = 'SaralPay Employee' and fieldname = 'bank_account' and encrypted = 1
            and name in %(names)s""",
            {"names": employees},
        )
    )
    return {
        name: {"number": decrypt(stored[name]) if stored.get(name) else "", "ifsc": codes.get(name) or ""}
        for name in employees
    }


def encrypted_accounts(employees: list[str]) -> str:
    return encrypt(json.dumps(_accounts(employees)))


def payments(pay_run, result: dict, accounts: dict | None = None) -> BankList | None:
    """Uses the bank details locked at approval. None if they were not recorded then."""
    if accounts is None:
        accounts = accounts_for(pay_run, result)
    if accounts is None:
        return None
    return bank_list(
        # A final settlement may already be paid, in full or in part
        [
            (s["id"], s["name"], Decimal(s["settlement"]["to_pay"] if "settlement" in s else s["net"]))
            for s in result["payslips"]
        ],
        {name: BankAccount(**account) for name, account in accounts.items()},
    )


def accounts_for(pay_run, result: dict) -> dict[str, dict] | None:
    if pay_run.status == "Draft":
        return _accounts([s["id"] for s in result["payslips"]])
    return json.loads(decrypt(pay_run.bank_details)) if pay_run.bank_details else None


def changed_accounts(pay_run, accounts: dict[str, dict]) -> set[str]:
    """People whose bank details differ from the last paid month, a common sign of payroll fraud."""
    last = frappe.db.get_value(
        "SaralPay Pay Run",
        {"status": "Paid", "month": ("<", pay_run.month), "bank_details": ("is", "set")},
        "bank_details",
        order_by="month desc",
    )
    before = json.loads(decrypt(last)) if last else {}
    return {name for name, account in accounts.items() if name in before and before[name] != account}


def apply_attendance(pay_run) -> dict[str, dict]:
    """Tidy the saved marks and work out unpaid days from them, for everyone whose attendance was entered."""
    people = {p.name: p for p in employees_in(pay_run.month)}
    when, totals = Period(**period(pay_run.month)), {}
    for row in pay_run.entries:
        person = people.get(row.employee)
        if not row.attendance or not person:
            continue
        service = [getdate(d) if d else None for d in (person.joined_on, person.left_on)]
        try:
            days = parse_month(json.loads(row.attendance), when, *service)
        except ValueError as error:
            frappe.throw(_("Attendance for {0}, {1}").format(person.employee_name, error))
        if not any(days):
            row.attendance = None
            continue
        total = summarise(days, when, *service)
        row.attendance = json.dumps([str(day or "") for day in days], separators=(",", ":"))
        row.unpaid_days = float(total.unpaid)
        totals[row.employee] = {"worked": float(total.worked), "unmarked": total.unmarked}
    return totals


def attendance_days(pay_run) -> dict[str, list]:
    """Parsed marks by employee, for the registers."""
    when = Period(**period(pay_run.month))
    return {
        row.employee: parse_month(json.loads(row.attendance), when)
        for row in pay_run.entries
        if row.attendance
    }


def get_pan(employee: str) -> str:
    return get_decrypted_password("SaralPay Employee", employee, "pan", raise_exception=False) or ""


def register_record(person) -> dict:
    """One employee as Form I needs it. The form asks for the full Aadhaar, PAN and bank account numbers."""
    full, surname = person.employee_name, person.surname or ""
    monthly = sum(Decimal(item["amount"]) for item in salary(person))
    return {
        **person,
        "id": person.name,
        "name": full.removesuffix(surname).strip() or full if surname else full,
        "pay": f"{monthly:,} a month",
        "pension": "EPS" if person.epf_member and person.eps_member else "",
        "exit_reason": person.esic_leaving_reason if person.left_on else "",
        **{
            field: get_decrypted_password("SaralPay Employee", person.name, field, raise_exception=False)
            or ""
            for field in ("aadhaar", "pan", "bank_account")
        },
    }
