"""Sign-in settings suited to payroll. Applied once, so an administrator can change them afterwards."""

import frappe

SIGN_IN = {
    "session_expiry": "12:00",  # hours without activity; Frappe allows a week
    "allow_consecutive_login_attempts": 5,
    "minimum_password_score": "3",
    "login_with_email_link": 0,
}


def secure_sign_in():
    settings = frappe.get_doc("System Settings")
    settings.update(SIGN_IN)
    settings.flags.ignore_mandatory = True
    settings.save(ignore_permissions=True)
