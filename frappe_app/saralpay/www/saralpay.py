import json

import frappe

from saralpay.api import can_use

no_cache = 1


def get_context(context):
    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/login?redirect-to=/saralpay"
        raise frappe.Redirect(302)  # browsers remember a permanent redirect
    if not can_use():
        raise frappe.PermissionError("Ask your SaralPay admin to give you access.")
    with open(frappe.get_app_path("saralpay", "public", "ui", ".vite", "manifest.json")) as file:
        entry = json.load(file)["index.html"]
    context.script = entry["file"]
    context.styles = entry.get("css", [])
    context.csrf_token = frappe.sessions.get_csrf_token()
    frappe.db.commit()  # a new token must be stored before the screens use it
