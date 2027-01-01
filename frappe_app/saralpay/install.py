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


def open_sign_up():
    """Anyone may ask for an account, but it opens nothing until a SaralPay admin gives it access.

    People with access also enter a code sent by email. Frappe's own Administrator account does not,
    so that a broken mail server cannot lock everyone out.
    """
    settings = frappe.get_doc("System Settings")
    settings.update(
        {
            "enable_two_factor_auth": 1,
            "two_factor_method": "Email",
            "otp_issuer_name": "SaralPay",
            "max_signups_allowed_per_hour": 20,
            "reset_password_link_expiry_duration": 24 * 60 * 60,
            "app_name": "SaralPay",
        }
    )
    settings.flags.ignore_mandatory = True
    settings.save(ignore_permissions=True)
    frappe.db.set_value("Role", "All", "two_factor_auth", 0)  # Frappe turns this on for every account
    for role in ("SaralPay Admin", "SaralPay Accountant"):
        frappe.db.set_value("Role", role, "two_factor_auth", 1)
    frappe.db.set_single_value("Website Settings", {"disable_signup": 0, "app_name": "SaralPay"})
    frappe.clear_cache()


def page_details(context):
    """The sign-in page's title, and the preview people see when its address is shared."""
    if context.get("path") != "login" and context.get("title") != "Login":
        return None
    title, about = "Sign in to SaralPay", "Payroll for small Indian firms that explains every rupee."
    image = frappe.utils.get_url("/assets/saralpay/preview.png")
    context.metatags.update({"description": about, "image": image, "twitter:card": "summary_large_image"})
    for site in ("og", "twitter"):
        context.metatags.update(
            {f"{site}:title": title, f"{site}:description": about, f"{site}:image": image}
        )
    context.metatags["og:type"] = "website"
    return {"title": title}


def brand():
    """SaralPay's own icon on Frappe's sign-in and password pages."""
    frappe.db.set_single_value("Website Settings", "favicon", "/assets/saralpay/logo.svg")
    frappe.clear_cache()
