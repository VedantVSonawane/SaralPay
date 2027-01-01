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
        if flt(self.advance_outstanding) > 0 and flt(self.advance_instalment) <= 0:
            frappe.throw(_("Enter the monthly instalment for the advance."))
        if self.joined_on and self.left_on and getdate(self.left_on) < getdate(self.joined_on):
            frappe.throw(_("The last working day is before the joining date."))
        self.ifsc = (self.ifsc or "").strip().upper()
        if self.ifsc and not re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", self.ifsc):
            frappe.throw(_("Enter an 11-character IFSC, such as ABCD0123456. The fifth character is a zero."))
        # Frappe encrypts the full number. Payslips and screens use only the last four digits.
        account = self.bank_account or ""
        if not account:
            self.bank_last4 = ""
        elif not self.is_dummy_password(account):
            self.bank_account = account = re.sub(r"[\s-]", "", account)
            if not re.fullmatch(r"[A-Za-z0-9]{6,20}", account):
                frappe.throw(_("Enter a bank account number of 6 to 20 letters and digits."))
            self.bank_last4 = account[-4:]
