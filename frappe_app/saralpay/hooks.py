app_name = "saralpay"
app_title = "SaralPay"
app_publisher = "SaralPay team"
app_description = "Explainable payroll for small Indian firms"
app_email = ""
app_license = "gpl-3.0"

home_page = "saralpay"
update_website_context = "saralpay.install.page_details"
app_logo_url = "/assets/saralpay/logo.svg"
signup_form_template = "saralpay/templates/signup.html"
welcome_email = "saralpay.people.welcome_subject"
after_install = ["saralpay.install.secure_sign_in", "saralpay.install.open_sign_up", "saralpay.install.brand"]
override_whitelisted_methods = {"frappe.core.doctype.user.user.sign_up": "saralpay.people.sign_up"}
add_to_apps_screen = [
    {
        "name": "saralpay",
        "logo": "/assets/saralpay/logo.svg",
        "title": "SaralPay",
        "route": "/saralpay",
        "has_permission": "saralpay.api.can_use",
    }
]
