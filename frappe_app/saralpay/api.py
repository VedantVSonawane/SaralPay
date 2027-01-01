"""What the SaralPay screens can ask for. Every call checks the person's role."""

import io
import json
import re
import zipfile

import frappe
from frappe import _
from frappe.utils import getdate, nowdate

from saralpay.payroll import (
    accounts_for,
    apply_attendance,
    approved_run,
    attendance_days,
    calculate,
    changed_accounts,
    employees_in,
    esic_leavers,
    firm_payload,
    payments,
    period,
    register_record,
    run_payload,
    salary,
)
from saralpay.saralpay.doctype.saralpay_pay_run.saralpay_pay_run import ENTRY_FIELDS

ROLES = ("SaralPay Admin", "SaralPay Accountant")
FIRM_FIELDS = ("firm_name", "address", "headcount", "epf_registered", "esic_registered", "epf_rate",
               "employer_name", "owner_name", "pan_tan", "lin", "state", "pt_registered", "lwf_registered")  # fmt: skip
CHALLANS = ("epf_challan", "esic_challan", "pt_challan", "lwf_challan")
SECRETS = {"bank_account": "bank_last4", "pan": "pan_last4", "aadhaar": "aadhaar_last4"}
EMPLOYEE_FIELDS = (
    "employee_name", "designation", "family_name", "date_of_birth", "joined_on", "left_on",
    "basic", "da", "hra", "special", "advance_outstanding", "advance_instalment",
    "uan",
    "ifsc",
    "esic_leaving_reason", "esic_number", "epf_member", "eps_member", "epf_on_actual_wages", "has_disability",
    "esic_covered_at_period_start", "pt_exempt", "lwf_excluded",
    "department", "surname", "gender", "place_of_birth", "nationality", "education", "category", "employment_type",
    "posting", "promotion", "mobile", "bank_name", "service_book", "identification_mark", "nominee",
    "family_details", "present_address", "permanent_address", "remarks",
)  # fmt: skip


def can_use() -> bool:
    return bool(set(ROLES) & set(frappe.get_roles()))


def _check():
    frappe.only_for(ROLES)


def _month(month: str) -> str:
    if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", str(month)):
        frappe.throw(_("Choose a wage month."))
    return month


def _log_access(what: str, month: str):
    """Record who took out personal data. Saved at once, because downloads do not otherwise write."""
    log = frappe.new_doc("Access Log")
    log.update({"user": frappe.session.user, "method": what, "reference_document": month})
    log.db_insert()
    frappe.db.commit()


def _run(month: str, lock: bool = False):
    """The saved pay run, or an unsaved empty draft."""
    if frappe.db.exists("SaralPay Pay Run", _month(month)):
        return frappe.get_doc("SaralPay Pay Run", month, for_update=lock)
    run = frappe.new_doc("SaralPay Pay Run")
    run.update({"month": month, "status": "Draft"})
    return run


def _person(record) -> dict:
    return {
        "id": record.name,
        **{last4: record.get(last4) or "" for last4 in SECRETS.values()},
        **{
            f: str(record.get(f)) if record.get(f) and f.endswith(("_on", "_birth")) else record.get(f)
            for f in EMPLOYEE_FIELDS
        },
    }


def _state(month: str, worked_out: tuple[dict, dict] | None = None) -> dict:
    """worked_out is a draft's result and attendance, if the caller has just calculated them."""
    run = _run(month)
    error, result, attendance = "", None, {}
    if run.status == "Draft" and worked_out:
        result, attendance = worked_out
    elif run.status == "Draft":
        try:
            attendance = apply_attendance(run)
            result = calculate(run_payload(run))
        except frappe.ValidationError as problem:
            error = str(problem)
            frappe.clear_messages()
    else:
        result = json.loads(run.result)
    leavers = result.get("esic_leavers", []) if result else []
    if run.status == "Draft":  # the ID lets the screens save a leaving reason
        leavers = [{"id": p.name, **row} for p, row in zip(esic_leavers(month), leavers, strict=False)]
    firm = frappe.get_doc("SaralPay Settings")
    return {
        "month": month,
        "status": run.status,
        "version": str(run.modified or ""),
        **{f: run.get(f) or "" for f in CHALLANS},
        "entries": {
            row.employee: {
                **{f: row.get(f) for f in ENTRY_FIELDS[1:]},
                "attendance": json.loads(row.attendance) if row.attendance else [],
            }
            for row in run.entries
        },
        "attendance": attendance,
        "employees": [_person(p) for p in frappe.get_all("SaralPay Employee", fields=["*"], order_by="name")],
        "in_month": [p.name for p in employees_in(month)],
        "firm": {f: firm.get(f) for f in FIRM_FIELDS},
        "result": result,
        "esic_leavers": leavers,
        "bank": _bank(run, result) if result else None,
        "error": error,
        "user": {
            "name": frappe.utils.get_fullname(),
            "is_admin": "SaralPay Admin" in frappe.get_roles(),
        },
        "history": history(run.name) if run.name else [],
    }


def _bank(run, result: dict) -> dict | None:
    """Totals only. Full account numbers leave the server only in the admin's bank file."""
    accounts = accounts_for(run, result)
    listed = payments(run, result, accounts)
    changed = changed_accounts(run, accounts) if accounts else set()
    return listed and {
        "changed": [s["name"] for s in result["payslips"] if s["id"] in changed],
        "count": len(listed.payments),
        "total": str(listed.total),
        "unlisted": [{"name": u.name, "amount": str(u.amount), "reason": u.reason} for u in listed.unlisted],
        "checks": listed.checks,
    }


def history(name: str) -> list[dict]:
    """Status changes from Frappe's change log, newest first."""
    events = []
    for row in frappe.get_all(
        "Version",
        filters={"ref_doctype": "SaralPay Pay Run", "docname": name},
        fields=["owner", "creation", "data"],
        order_by="creation desc",
        limit=100,
    ):
        for field, old, new in json.loads(row.data or "{}").get("changed") or []:
            if field == "status":
                events.append(
                    {
                        "who": frappe.utils.get_fullname(row.owner),
                        "when": str(row.creation)[:16],
                        "from": old,
                        "to": new,
                    }
                )
    return events


@frappe.whitelist()
def get_state(month: str) -> dict:
    _check()
    return _state(_month(month))


@frappe.whitelist(methods=["POST"])
def save_firm(firm: dict, month: str) -> dict:
    _check()
    doc = frappe.get_doc("SaralPay Settings")
    doc.update({f: firm[f] for f in FIRM_FIELDS if f in firm})
    doc.save()
    return _state(_month(month))


@frappe.whitelist(methods=["POST"])
def save_employee(employee: dict, month: str) -> dict:
    _check()
    if employee.get("id"):
        doc = frappe.get_doc("SaralPay Employee", employee["id"])
    else:
        doc = frappe.new_doc("SaralPay Employee")
    doc.update({f: employee[f] if employee[f] != "" else None for f in EMPLOYEE_FIELDS if f in employee})
    for field in SECRETS:
        if employee.get(field):
            doc.set(field, str(employee[field]).strip())
    doc.save()
    return _state(_month(month))


@frappe.whitelist(methods=["POST"])
def remove_employee(employee: str, month: str) -> dict:
    """Only for someone added by mistake. People with payroll history are kept."""
    _check()
    if frappe.db.sql(
        """select 1 from `tabSaralPay Pay Run` where status != 'Draft' and snapshot like %s limit 1""",
        (f'%"id": {json.dumps(employee)}%',),
    ):
        frappe.throw(_("This person is in an approved pay run. Enter their last working day instead."))
    for name in frappe.get_all("SaralPay Pay Entry", {"employee": employee}, pluck="parent", distinct=True):
        run = frappe.get_doc("SaralPay Pay Run", name)
        run.entries = [row for row in run.entries if row.employee != employee]
        run.save()
    frappe.delete_doc("SaralPay Employee", employee)
    return _state(_month(month))


@frappe.whitelist(methods=["POST"])
def save_entries(month: str, entries: dict, version: str = "") -> dict:
    """Save the month's entries. Entries the engine refuses are not saved."""
    _check()
    run = _run(month, lock=True)
    if run.status != "Draft":
        frappe.throw(_("This pay run is {0}, so its amounts are locked.").format(run.status.lower()))
    if str(run.modified or "") != version:
        frappe.throw(_("Someone else changed this pay run. Refresh the page to see their changes."))
    allowed = {p.name for p in employees_in(month)}
    rows = []
    for employee, entry in entries.items():
        values = {f: entry.get(f) or None for f in ENTRY_FIELDS[1:]}
        marks = [str(mark or "").strip() for mark in values["attendance"] or []]
        values["attendance"] = json.dumps(marks) if any(marks) else None
        if employee in allowed and any(values.values()):
            rows.append({"employee": employee, **values})
    run.set("entries", rows)
    attendance = apply_attendance(run)
    result = calculate(run_payload(run))
    run.save()
    return _state(month, (result, attendance))


@frappe.whitelist(methods=["POST"])
def change_status(month: str, action: str, version: str = "") -> dict:
    _check()
    run = _run(month, lock=True)
    if str(run.modified or "") != version:
        frappe.throw(_("Someone else changed this pay run. Refresh the page to see their changes."))
    if run.is_new():
        run.insert()
    if action == "approve":
        run.approve()
    elif action == "return_to_draft":
        run.return_to_draft()
    elif action == "mark_paid":
        run.mark_paid()
    else:
        frappe.throw(_("Unknown action"))
    return _state(month)


@frappe.whitelist(methods=["POST"])
def save_challans(month: str, challans: dict) -> dict:
    _check()
    run = _run(month, lock=True)
    if run.status == "Draft":
        frappe.throw(_("Approve the pay run before recording challan numbers."))
    run.update({f: str(challans.get(f) or "").strip() for f in CHALLANS})
    run.save()
    return _state(month)


@frappe.whitelist()
def salary_check(month: str, basic=0, da=0, hra=0, special=0) -> dict:
    """Try out a salary. Nothing is saved."""
    _check()
    person = {
        "id": "X",
        "name": "Example",
        "salary": salary(frappe._dict(basic=basic, da=da, hra=hra, special=special)),
    }
    return calculate(
        {"firm": firm_payload(), "period": period(_month(month)), "employees": [person], "months": {}}
    )


@frappe.whitelist()
def payslip(month: str, employee: str) -> str:
    from saralpay_engine.payslip import payslip_html

    _check()
    pay_run = _run(month)
    run = approved_run(pay_run)
    issued = getdate(pay_run.approved_on or nowdate())
    for slip in run.payslips:
        if slip.employee.id == employee:
            return payslip_html(run, slip, issued)
    frappe.throw(_("That person is not in this month's pay run."))


@frappe.whitelist()
def files(month: str):
    """Download payslips and filing files for an approved pay run as one ZIP."""
    from saralpay_engine.output import build_files

    _check()
    pay_run = _run(month)
    if pay_run.status == "Draft":
        frappe.throw(_("Approve the pay run before downloading files."))
    contents, _blocked = build_files(approved_run(pay_run), getdate(pay_run.approved_on))
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for path, content in contents.items():
            archive.writestr(path, content)
    _log_access("SaralPay payslips and filing files", month)
    frappe.local.response.filename = f"saralpay-{month}.zip"
    frappe.local.response.filecontent = buffer.getvalue()
    frappe.local.response.type = "download"


@frappe.whitelist()
def bank_file(month: str):
    """Salary transfers for the firm's bank, with full account numbers, so only for admins."""
    from saralpay_engine.bank import bank_xls
    from saralpay_engine.models import Period

    frappe.only_for("SaralPay Admin")
    run = _run(month)
    if run.status == "Draft":
        frappe.throw(_("Approve the pay run before downloading the bank payment list."))
    listed = payments(run, json.loads(run.result))
    if listed is None:
        frappe.throw(_("This pay run was approved before SaralPay made bank payment lists."))
    if not listed.payments:
        frappe.throw(_("No one in this pay run can be paid by bank transfer."))
    _log_access("SaralPay bank payment list", month)
    frappe.local.response.filename = f"bank-payments-{month}.xls"
    frappe.local.response.filecontent = bank_xls(listed, Period(**period(month)))
    frappe.local.response.type = "download"


@frappe.whitelist()
def register(form: str, month: str) -> str:
    """A register in the national form or the chosen State's, as a page to print."""
    from saralpay_engine import registers

    _check()
    settings = frappe.get_doc("SaralPay Settings")
    firm = registers.Establishment(
        settings.firm_name or "",
        settings.employer_name or "",
        settings.owner_name or "",
        settings.pan_tan or "",
        settings.lin or "",
        settings.state or "",
    )
    if form == "employees":
        frappe.only_for("SaralPay Admin")  # has full Aadhaar, PAN and bank account numbers
        people = frappe.get_all("SaralPay Employee", fields=["*"], order_by="name")
        if not people:
            frappe.throw(_("Add employees first."))
        _log_access("SaralPay employee register", _month(month))
        return registers.employee_register_html(firm, [register_record(p) for p in people])
    pay_run = _run(month)
    if form == "attendance":
        draft = pay_run.status == "Draft"
        if draft:
            apply_attendance(pay_run)
        return registers.attendance_register_html(
            approved_run(pay_run), firm, attendance_days(pay_run), draft
        )
    if form != "wages":
        frappe.throw(_("Unknown register"))
    if pay_run.status == "Draft":
        frappe.throw(_("Approve the pay run first, so the amounts in the wage register cannot change."))
    paid_on = getdate(pay_run.paid_on) if pay_run.paid_on else None
    return registers.wage_register_html(approved_run(pay_run), firm, attendance_days(pay_run), paid_on)
