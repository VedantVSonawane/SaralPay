"""Who can sign in: sign-up, the admin's People page and each person's own profile."""

import html
import re

import frappe
import frappe.twofactor
from frappe import _
from frappe.core.doctype.user import user as frappe_user
from frappe.rate_limiter import rate_limit
from frappe.sessions import clear_sessions
from frappe.utils import add_to_date, get_url, now_datetime, validate_email_address
from frappe.website.utils import is_signup_disabled

ACCESS = {"Admin": "SaralPay Admin", "Accountant": "SaralPay Accountant"}


def email_off() -> bool:
    """True while every email goes to the test inbox instead of a real mailbox."""
    return frappe.conf.mail_server in (None, "", "inbox")


def emails_failed() -> int:
    week = add_to_date(now_datetime(), days=-7)
    return frappe.db.count("Email Queue", {"status": "Error", "creation": (">", week)})


def welcome_subject() -> str:
    return _("Set your SaralPay password")


def _admin():
    frappe.only_for(ACCESS["Admin"])


def plain(name: str) -> str:
    """Frappe saves O'Brien as O&#39;Brien. The screens escape names themselves."""
    return html.unescape(name or "")


def _clean_name(name: str) -> str:
    name = plain(name).strip()
    if not name or len(name) > 100 or re.search(r"[<>]", name):
        frappe.throw(_("Enter a name of up to 100 characters, without < or >."))
    return name


def _create(email: str, name: str, role: str = ""):
    """Frappe emails the new person a link to set a password."""
    user = frappe.new_doc("User")
    user.update({"email": email, "first_name": _clean_name(name), "send_welcome_email": 1})
    if role:
        user.append("roles", {"role": role})
    else:
        user.user_type = "Website User"
    user.flags.ignore_permissions = True
    user.insert()
    return user


def _access(roles) -> str:
    return next((name for name, role in ACCESS.items() if role in roles), "")


def _accounts() -> list[dict]:
    """Everyone except Frappe's own accounts and the people who run the server."""
    roles = {}
    for row in frappe.get_all("Has Role", filters={"parenttype": "User"}, fields=["parent", "role"]):
        roles.setdefault(row.parent, set()).add(row.role)
    return [
        {
            "id": user.name,
            "name": plain(user.full_name),
            "email": user.email,
            "enabled": bool(user.enabled),
            "access": _access(roles.get(user.name, ())),
            "confirmed": bool(user.last_password_reset_date or user.last_login),
            "last_active": str(user.last_active or "")[:16],
        }
        for user in frappe.get_all(
            "User",
            filters={"name": ("not in", ("Administrator", "Guest"))},
            fields=["name", "full_name", "email", "enabled", "last_active", "last_login", "last_password_reset_date"],
            order_by="creation desc",
        )
        if "System Manager" not in roles.get(user.name, ())
    ]  # fmt: skip


def waiting() -> int:
    return sum(a["enabled"] and not a["access"] for a in _accounts())


def _other_account(user: str):
    """Admins cannot change their own access, so there is always at least one admin left."""
    _admin()
    if user == frappe.session.user:
        frappe.throw(_("Ask another admin to change your own access."))
    if user not in {a["id"] for a in _accounts()}:
        frappe.throw(_("SaralPay cannot change that account."))
    doc = frappe.get_doc("User", user)
    doc.flags.ignore_permissions = True
    return doc


def _email(user, subject: str, message: str):
    try:
        frappe.sendmail(recipients=user.email, subject=subject, message=message, delayed=False)
    except Exception:  # noqa: BLE001  the change itself is saved, so only record that the email failed
        frappe.clear_messages()
        frappe.log_error("SaralPay could not send an email")


@frappe.whitelist(allow_guest=True, methods=["POST"])
@rate_limit(limit=10, seconds=60 * 60)
def sign_up(email: str, full_name: str, redirect_to: str = "") -> tuple[int, str]:
    """Replaces Frappe's sign-up. Never says whether an email address already has an account."""
    if is_signup_disabled():
        frappe.throw(_("Sign-up is turned off. Ask an admin at your firm to invite you."))
    email = email.strip().lower()
    if not validate_email_address(email):
        frappe.throw(_("Enter a valid email address."))
    _clean_name(full_name)
    if not frappe.db.exists("User", email):
        if frappe.db.get_creation_count("User", 60) >= frappe.utils.cint(
            frappe.get_system_settings("max_signups_allowed_per_hour") or 20
        ):
            frappe.throw(_("Too many people signed up in the past hour. Try again later."))
        if not _create(email, full_name).flags.email_sent:
            return 2, _("Your account is made, but the email could not be sent. Ask an admin at your firm.")
    if email_off():
        return 1, _("SaralPay cannot send real email yet. Ask the person who runs it for your password link.")
    return 1, _("Check your email for a link to set your password. If you already have an account, sign in.")


@frappe.whitelist()
def accounts() -> list[dict]:
    _admin()
    return _accounts()


@frappe.whitelist(methods=["POST"])
def invite(email: str, full_name: str, access: str) -> list[dict]:
    _admin()
    email = email.strip().lower()
    if not validate_email_address(email) or access not in ACCESS:
        frappe.throw(_("Enter a valid email address and what they can do."))
    if frappe.db.exists("User", email):
        frappe.throw(_("That email address already has an account. Find it in the list."))
    _create(email, full_name, ACCESS[access])
    return _accounts()


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=20, seconds=60 * 60, ip_based=False, user_based=True)
def send_link(user: str) -> list[dict]:
    """Send the link to set a password again. The earlier link stops working."""
    doc = _other_account(user)
    if not doc.enabled or doc.last_password_reset_date or doc.last_login:
        frappe.throw(_("They have already set a password. They can use Forgot password on the sign-in page."))
    doc.send_welcome_mail_to_user()
    return _accounts()


@frappe.whitelist(methods=["POST"])
def set_access(user: str, access: str) -> list[dict]:
    doc = _other_account(user)
    if access not in ACCESS:
        frappe.throw(_("Choose Admin or Accountant."))
    was_waiting = not _access({r.role for r in doc.roles})
    doc.set("roles", [r for r in doc.roles if r.role not in ACCESS.values()])
    doc.append("roles", {"role": ACCESS[access]})
    doc.save()
    clear_sessions(user, force=True)  # the new access applies from their next sign-in
    if was_waiting:
        link = get_url("/saralpay", allow_header_override=False)
        _email(
            doc,
            _("You can now use SaralPay"),
            f'<p>Your account is approved. <a href="{link}">Open SaralPay</a>.</p>',
        )
    return _accounts()


@frappe.whitelist(methods=["POST"])
def set_enabled(user: str, enabled: bool) -> list[dict]:
    doc = _other_account(user)
    doc.enabled = int(enabled)
    doc.save()
    if not enabled:
        clear_sessions(user, force=True)
    return _accounts()


@frappe.whitelist()
def profile() -> dict:
    frappe.only_for(tuple(ACCESS.values()))
    user = frappe.get_doc("User", frappe.session.user)
    return {
        "name": plain(user.full_name),
        "email": user.email,
        "access": _access(frappe.get_roles()),
        "two_step": bool(frappe.twofactor.two_factor_is_enabled(user.name)),
        "other_devices": max(frappe.db.count("Sessions", {"user": user.name}) - 1, 0),
    }


@frappe.whitelist(methods=["POST"])
def save_name(name: str) -> dict:
    frappe.only_for(tuple(ACCESS.values()))
    name = _clean_name(name)
    user = frappe.get_doc("User", frappe.session.user)
    user.update({"first_name": name, "middle_name": "", "last_name": ""})
    user.save(ignore_permissions=True)
    return profile()


@frappe.whitelist(methods=["POST"])
@rate_limit(limit=10, seconds=60 * 60, ip_based=False, user_based=True)
def change_password(old: str, new: str):
    """Checks the old password and signs out every other device."""
    frappe.only_for(tuple(ACCESS.values()))
    if not old:
        frappe.throw(_("Enter your current password."))
    frappe_user.update_password(new, logout_all_sessions=1, old_password=old)


@frappe.whitelist(methods=["POST"])
def sign_out_others() -> dict:
    frappe.only_for(tuple(ACCESS.values()))
    clear_sessions(keep_current=True, force=True)
    return profile()
