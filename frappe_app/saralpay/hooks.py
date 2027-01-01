app_name = "saralpay"
app_title = "SaralPay"
app_publisher = "SaralPay team"
app_description = "Explainable payroll for small Indian firms"
app_email = "team@example.com"
app_license = "gpl-3.0"

home_page = "saralpay"
after_install = ["saralpay.install.secure_sign_in", "saralpay.install.open_sign_up"]
override_whitelisted_methods = {"frappe.core.doctype.user.user.sign_up": "saralpay.people.sign_up"}
add_to_apps_screen = [
    {
        "name": "saralpay",
        "logo": "/assets/frappe/images/frappe-framework-logo.svg",
        "title": "SaralPay",
        "route": "/saralpay",
        "has_permission": "saralpay.api.can_use",
    }
]
