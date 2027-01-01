import json
import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, now_datetime

from saralpay.payroll import apply_attendance, calculate, encrypted_accounts, run_payload

ENTRY_FIELDS = (
    "employee",
    "unpaid_days",
    "overtime_hours",
    "bonus",
    "arrears",
    "reimbursement",
    "esic_zero_days_reason",
    "attendance",
    "leaving_reason",
    "leave_days",
    "settled_amount",
    "settled_on",
)
LOCK_FIELDS = (
    "status",
    "approved_by",
    "approved_on",
    "paid_by",
    "paid_on",
    "snapshot",
    "result",
    "bank_details",
)


class SaralPayPayRun(Document):
    """Draft, then Approved, then Paid. Only the methods below can change the status."""

    def validate(self):
        if not re.fullmatch(r"20\d\d-(0[1-9]|1[0-2])", self.month or ""):
            frappe.throw(_("Enter the wage month as YYYY-MM."))
        people = [e.employee for e in self.entries]
        if len(set(people)) != len(people):
            frappe.throw(_("An employee is listed twice in this pay run."))
        if self.flags.changing_status:
            return
        if self.status == "Draft":
            apply_attendance(self)
        before = self.get_doc_before_save()
        if not before:
            if self.status != "Draft" or any(self.get(f) for f in LOCK_FIELDS if f != "status"):
                frappe.throw(_("A new pay run must start as a draft."))
            return
        if any(str(before.get(f) or "") != str(self.get(f) or "") for f in LOCK_FIELDS):
            frappe.throw(_("Use the SaralPay screens to approve, reopen or pay a pay run."))
        if before.status != "Draft" and _entries(before) != _entries(self):
            frappe.throw(_("This pay run is {0}, so its amounts are locked.").format(before.status.lower()))

    def on_trash(self):
        if self.status != "Draft":
            frappe.throw(_("An approved or paid pay run cannot be deleted."))

    def approve(self):
        self._require("Draft")
        unpaid = frappe.db.get_value(
            "SaralPay Pay Run", {"status": "Approved", "name": ("!=", self.name)}, "name"
        )
        if unpaid:  # its advance recoveries are not yet taken off the balances
            frappe.throw(
                _("Mark {0} as paid, or return it to draft, before approving another month.").format(unpaid)
            )
        apply_attendance(self)
        payload = run_payload(self)
        if not payload["employees"]:
            frappe.throw(_("There is no one to pay in this month."))
        result = calculate(payload)
        to_fix = [s["name"] for s in result["payslips"] if any(w["blocking"] for w in s["warnings"])]
        if to_fix:
            frappe.throw(_("Fix the marked items before approving: {0}").format(", ".join(to_fix)))
        # Paid is final, so a leaver missing from the ESIC file could not be added later
        problems = [p for leaver in result["esic_leavers"] for p in leaver["problems"]]
        if problems:
            frappe.throw(_("Fix these before approving: {0}").format(" ".join(problems)))
        self.update(
            {
                "status": "Approved",
                "approved_by": frappe.session.user,
                "approved_on": now_datetime(),
                "snapshot": json.dumps(payload, indent=1),
                "result": json.dumps(result, indent=1),
                # Locked with the amounts, so pay cannot be redirected after approval
                "bank_details": encrypted_accounts([s["id"] for s in result["payslips"]]),
            }
        )
        self._save_status()

    def return_to_draft(self):
        self._require("Approved")
        self.update(
            {
                "status": "Draft",
                "approved_by": None,
                "approved_on": None,
                "snapshot": None,
                "result": None,
                "bank_details": None,
            }
        )
        self._save_status()

    def mark_paid(self):
        """Also takes this month's recoveries off each employee's advance."""
        self._require("Approved")
        for slip in json.loads(self.result)["payslips"]:
            recovered = sum(flt(x["amount"]) for x in slip["deductions"] if x["code"] == "ADVANCE")
            if recovered:
                employee = frappe.get_doc("SaralPay Employee", slip["id"], for_update=True)
                employee.advance_outstanding = max(0, flt(employee.advance_outstanding - recovered, 2))
                employee.save()
        self.update({"status": "Paid", "paid_by": frappe.session.user, "paid_on": now_datetime()})
        self._save_status()

    def _require(self, status):
        frappe.only_for("SaralPay Admin")
        if self.status != status:
            frappe.throw(
                _("This pay run is {0}. Refresh the page and try again.").format(self.status.lower())
            )

    def _save_status(self):
        self.flags.changing_status = True
        self.save()
        self.flags.changing_status = False


def _entries(doc):
    return [
        tuple(
            str(row.get(f) or "")
            if f in ("employee", "esic_zero_days_reason", "attendance", "leaving_reason", "settled_on")
            else flt(row.get(f))
            for f in ENTRY_FIELDS
        )
        for row in doc.entries
    ]
