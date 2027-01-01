import json
import secrets

import frappe

from saralpay.api import can_use

no_cache = 1

# Only SaralPay's own files may load. Payslips open in a frame that inherits this, and use inline styles.
POLICY = (
    "default-src 'none'; script-src 'self' 'nonce-{nonce}'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; font-src 'self' data:; connect-src 'self'; frame-src 'self'; "
    "base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
)


def get_context(context):
    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/login?redirect-to=/saralpay"
        raise frappe.Redirect(302)  # browsers remember a permanent redirect
    if not can_use():
        context.waiting = True  # signed up, but no admin has given them access yet
        context.sign_out_token = frappe.sessions.get_csrf_token()
        frappe.db.commit()
        return
    with open(frappe.get_app_path("saralpay", "public", "ui", ".vite", "manifest.json")) as file:
        entry = json.load(file)["index.html"]
    context.script = entry["file"]
    context.styles = entry.get("css", [])
    context.nonce = secrets.token_urlsafe(16)
    frappe.local.response_headers.set("Content-Security-Policy", POLICY.format(nonce=context.nonce))
    context.csrf_token = frappe.sessions.get_csrf_token()
    frappe.db.commit()  # a new token must be stored before the screens use it
