import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt, getdate


class SaralPayEmployee(Document):
    def validate(self):
        for key in ("employee_name", "uan", "esic_number"):
            self.set(key, (self.get(key) or "").strip())
        if not self.employee_name:
            frappe.throw(_("Enter the employee's name."))
        if flt(self.basic) <= 0:
            frappe.throw(_("Enter a monthly basic pay above zero."))
        if found := self.problems():
            frappe.throw(found[0])

    def problems(self) -> list[str]:
        """Everything wrong besides a missing name or basic pay. Also tidies the values."""
        found = []
        if flt(self.advance_outstanding) > 0 and flt(self.advance_instalment) <= 0:
            found.append(_("Enter the monthly instalment for the advance."))
        if self.joined_on and self.left_on and getdate(self.left_on) < getdate(self.joined_on):
            found.append(_("The last working day is before the joining date."))
        self.ifsc = (self.ifsc or "").strip().upper()
        if self.ifsc and not re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", self.ifsc):
            found.append(_("Enter an 11-character IFSC, such as ABCD0123456. The fifth character is a zero."))
        # Frappe encrypts the full numbers. Payslips and screens use only the last four characters.
        for field, pattern, message in (
            (
                "bank_account",
                r"[A-Z0-9]{6,20}",
                _("Enter a bank account number of 6 to 20 letters and digits."),
            ),
            ("pan", r"[A-Z]{5}[0-9]{4}[A-Z]", _("Enter a 10-character PAN, such as ABCDE1234F.")),
            ("aadhaar", r"[0-9]{12}", _("Enter a 12-digit Aadhaar number.")),
        ):
            if not self._secret(field, pattern):
                found.append(message)
        return found

    def _secret(self, field, pattern) -> bool:
        value = self.get(field) or ""
        last4 = "bank_last4" if field == "bank_account" else f"{field}_last4"
        if not value:
            self.set(last4, "")
        elif not self.is_dummy_password(value):
            value = re.sub(r"[\s-]", "", value).upper()
            if not re.fullmatch(pattern, value):
                return False
            self.set(field, value)
            self.set(last4, value[-4:])
        return True
