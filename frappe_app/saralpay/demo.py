"""Made-up data and sign-ins for a demo: bench --site SITE execute saralpay.demo.load"""

import os

import frappe

PEOPLE = [
    {"employee_name": "Asha Patil", "gender": "Female", "family_name": "Sunil Patil", "designation": "Supervisor", "date_of_birth": "1992-04-10",
     "uan": "100000000001", "esic_number": "1000000001", "bank_account": "000000001234", "ifsc": "TEST0000001", "basic": 16000, "da": 4000,
     "advance_outstanding": 5000, "advance_instalment": 1000},
    {"employee_name": "Ravi Kumar", "gender": "Male", "family_name": "Mohan Kumar", "designation": "Manager", "date_of_birth": "1988-01-22",
     "uan": "100000000002", "bank_account": "000000005678", "ifsc": "TEST0000001", "basic": 30000, "hra": 12000, "esic_covered_at_period_start": "No"},
    # The UAN is missing on purpose, to show a warning
    {"employee_name": "Imran Shaikh", "gender": "Male", "family_name": "Yusuf Shaikh", "designation": "Helper", "date_of_birth": "1999-11-02",
     "esic_number": "1000000003", "bank_account": "000000009012", "ifsc": "TEST0000001", "basic": 6000, "hra": 12000},
]  # fmt: skip
USERS = [
    ("owner@example.com", "Demo Owner", "SaralPay Admin", "DEMO_OWNER_PASSWORD"),
    ("accountant@example.com", "Demo Accountant", "SaralPay Accountant", "DEMO_ACCOUNTANT_PASSWORD"),
]


def load():
    for email, name, role, variable in USERS:
        if not frappe.db.exists("User", email):
            user = frappe.new_doc("User")
            user.update(
                {"email": email, "first_name": name, "send_welcome_email": 0, "user_type": "System User"}
            )
            user.new_password = os.environ[variable]
            user.append("roles", {"role": role})
            user.insert()
    if not frappe.db.count("SaralPay Employee"):
        firm = frappe.get_doc("SaralPay Settings")
        firm.update({"firm_name": "Sample Traders (made-up data)", "address": "1 Example Road, Sample City", "headcount": 22,
                     "epf_registered": 1, "esic_registered": 1, "epf_rate": "12",
                     "state": "Maharashtra", "pt_registered": 1, "lwf_registered": 1})  # fmt: skip
        firm.save()
        for person in PEOPLE:
            frappe.get_doc({"doctype": "SaralPay Employee", **person}).insert()
    frappe.db.commit()
