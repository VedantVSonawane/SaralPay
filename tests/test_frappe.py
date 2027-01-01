"""Sign-in, saving, roles and locking, tested against a running SaralPay with the sample data.

Uses far-off months and its own employees, and leaves them behind, so run it only on a test copy:
    $env:SARALPAY_URL = "http://127.0.0.1:8200"; python -m pytest tests/test_frappe.py
"""

import base64
import io
import json
import os
import random
import re
import time
import zipfile
from datetime import datetime
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import quote
from urllib.request import HTTPCookieProcessor, Request, build_opener

import pytest

URL = os.environ.get("SARALPAY_URL")
pytestmark = pytest.mark.skipif(not URL, reason="Set SARALPAY_URL to test a running copy")
INBOX = os.environ.get("SARALPAY_INBOX", "http://127.0.0.1:8025")
ENV = Path(__file__).parent.parent / "deploy" / ".env"


def newest_email(to, subject):
    """The text of the newest email in the test inbox."""
    query = quote(f'to:"{to}" subject:"{subject}"')
    for _ in range(20):
        with build_opener().open(f"{INBOX}/api/v1/search?query={query}", timeout=10) as found:
            messages = json.load(found)["messages"]
        if messages:
            with build_opener().open(f"{INBOX}/api/v1/message/{messages[0]['ID']}", timeout=10) as message:
                return json.load(message)["Text"]
        time.sleep(0.5)
    raise AssertionError(f"No email to {to} about {subject}")


class Person:
    def __init__(self, email=None, password=None):
        self.opener = build_opener(HTTPCookieProcessor(CookieJar()))
        self.token = ""
        if email:
            status, body = self.request("/api/method/login", {"usr": email, "pwd": password})
            assert status == 200
            first = json.loads(body)
            assert "verification" in first, "Two-step sign-in is off"
            code = re.search(r"\b(\d{6})\b", newest_email(email, "Verification Code"))[1]
            status, _ = self.request("/api/method/login", {"otp": code, "tmp_id": first["tmp_id"]})
            assert status == 200
            page = self.request("/saralpay")[1].decode()
            self.token = re.search(r'csrf_token = "(\w+)"', page)[1]

    def request(self, path, data=None, method=None):
        body = None if data is None else json.dumps(data).encode()
        headers = {"Content-Type": "application/json", "Accept": "application/json"}
        if self.token:
            headers["X-Frappe-CSRF-Token"] = self.token
        try:
            with self.opener.open(Request(URL + path, body, headers, method=method), timeout=30) as r:
                return r.status, r.read()
        except HTTPError as error:
            return error.code, error.read()

    def call(self, name, **data):
        status, body = self.request(f"/api/method/saralpay.api.{name}", data)
        return status, json.loads(body)

    def ok(self, name, **data):
        status, body = self.call(name, **data)
        assert status == 200, body.get("_server_messages") or body
        return body["message"]

    def refused(self, name, text="", **data):
        status, body = self.call(name, **data)
        assert status in (403, 409, 417), body
        assert text in str(body), body


@pytest.fixture(scope="module")
def passwords():
    return dict(line.split("=", 1) for line in ENV.read_text().splitlines() if "=" in line)


@pytest.fixture(scope="module")
def owner(passwords):
    person = Person("owner@example.com", passwords["OWNER_PASSWORD"])
    # An interrupted test run can leave a month approved, which blocks approving another
    _, body = person.request('/api/resource/SaralPay%20Pay%20Run?filters={"status":"Approved"}')
    for run in json.loads(body)["data"]:
        version = person.ok("get_state", month=run["name"])["version"]
        person.ok("change_status", month=run["name"], action="return_to_draft", version=version)
    return person


@pytest.fixture(scope="module")
def accountant(passwords):
    return Person("accountant@example.com", passwords["ACCOUNTANT_PASSWORD"])


def month_after(month):
    year, number = map(int, month.split("-"))
    return f"{year + number // 12}-{number % 12 + 1:02}"


@pytest.fixture
def month(owner):
    """A month nobody has used, with its own employee who works only in that month."""
    for _ in range(50):
        year, number = random.randint(2040, 2098), random.randint(1, 12)
        chosen = f"{year}-{number:02}"
        # A draft in the month before would hold up income tax
        before = f"{year - (number == 1)}-{(number - 2) % 12 + 1:02}"
        states = [owner.ok("get_state", month=m) for m in (chosen, month_after(chosen), before)]
        # Someone who left the month before would also have to be reported, and someone an earlier
        # run left behind would still need a leaving reason
        left_behind = [p for s in states for p in s["employees"] if p["left_on"] and p["id"] in s["in_month"]]
        if not left_behind and not any(s["version"] or s["esic_leavers"] for s in states):
            return chosen
    raise AssertionError("No unused month found")


def add_person(who, month, **fields):
    number = str(random.randint(10**9, 10**10 - 1))
    employee = {
        "employee_name": "Test Person",
        "gender": "Male",
        "date_of_birth": "2039-01-01",  # under 65 in every month tested
        "joined_on": f"{month}-01",
        "left_on": f"{month}-28",
        "uan": f"10{number}",
        "esic_number": number,
        "basic": 20000,
        "advance_outstanding": 1500,
        "advance_instalment": 1000,
        **fields,
    }
    state = who.ok("save_employee", employee=employee, month=month)
    return next(p["id"] for p in state["employees"] if p["uan"] == employee["uan"])


def prepare(who, month):
    """The sample employees are in every month. Fill in Imran's UAN, and the earlier pay of anyone who owes income tax."""
    state = who.ok("get_state", month=month)
    for p in state["employees"]:
        if p["id"] in state["in_month"] and not p["uan"]:
            state = who.ok("save_employee", employee={"id": p["id"], "uan": "100000000003"}, month=month)
    for slip in state["result"]["payslips"]:
        if any(w["code"] == "TDS_HISTORY" for w in slip["warnings"]):
            who.ok("save_employee", employee={"id": slip["id"], "outside_salary": 1}, month=month)


def test_guests_see_only_the_sign_in_page():
    guest = Person()
    page = guest.request("/saralpay")[1].decode()
    assert "csrf_token =" not in page or "/assets/saralpay/ui/" not in page
    assert guest.call("get_state", month="2026-10")[0] == 403
    assert guest.request("/api/resource/SaralPay%20Employee")[0] == 403


def test_health_says_little_to_guests():
    status, body = Person().request("/api/method/saralpay.api.health")
    assert status == 200 and json.loads(body)["message"] == {"status": "ok", "down": []}


def test_page_allows_only_its_own_scripts(owner):
    with owner.opener.open(URL + "/saralpay", timeout=30) as page:
        policy, html = page.headers["Content-Security-Policy"], page.read().decode()
    nonce = re.search(r"script-src 'self' 'nonce-([\w-]+)'", policy)[1]
    assert html.count("<script nonce=") == html.count(f'nonce="{nonce}"') == 2
    assert "default-src 'none'" in policy and "frame-ancestors 'none'" in policy


def test_screen_errors_reach_the_admin(owner, accountant, month):
    before = owner.ok("get_state", month=month)["system"]["errors"]
    assert accountant.call("report_screen_error", message="Test error", details="x" * 9000)[0] == 200
    system = owner.ok("get_state", month=month)["system"]
    assert system["errors"] == before + 1
    assert accountant.ok("get_state", month=month)["system"] is None
    assert Person().call("report_screen_error", message="From a guest")[0] == 403


def test_sign_in_page_keeps_the_port(owner):
    with owner.opener.open(f"{URL}/login?redirect-to=/saralpay", timeout=30) as page:
        assert page.url == f"{URL}/saralpay"


def test_wrong_password_is_refused():
    assert Person().request("/api/method/login", {"usr": "nobody@example.com", "pwd": "x"})[0] == 401


def test_entries_are_saved_and_bad_ones_are_not(accountant, month):
    person = add_person(accountant, month)
    first = accountant.ok("save_entries", month=month, entries={person: {"unpaid_days": 1.5}}, version="")
    assert accountant.ok("get_state", month=month)["entries"][person]["unpaid_days"] == 1.5
    accountant.refused(
        "save_entries",
        "unpaid days",
        month=month,
        entries={person: {"unpaid_days": 40}},
        version=first["version"],
    )
    assert accountant.ok("get_state", month=month)["entries"][person]["unpaid_days"] == 1.5
    accountant.refused("save_entries", "Someone else", month=month, entries={}, version="old")


def test_bank_account_is_never_sent_back(accountant, month):
    person = add_person(accountant, month, bank_account="999988887777")
    everything = json.dumps(accountant.ok("get_state", month=month))
    assert "999988887777" not in everything and '"bank_last4": "7777"' in everything
    accountant.ok("save_employee", employee={"id": person, "designation": "Clerk"}, month=month)
    saved = next(p for p in accountant.ok("get_state", month=month)["employees"] if p["id"] == person)
    assert (saved["bank_last4"], saved["designation"]) == ("7777", "Clerk")
    raw = accountant.request(f"/api/resource/SaralPay%20Employee/{person}")[1].decode()
    assert "999988887777" not in raw


def test_accountant_cannot_do_admin_work(accountant, month):
    person = add_person(accountant, month)
    prepare(accountant, month)
    version = accountant.ok(
        "save_entries", month=month, entries={person: {"bonus": 1, "leaving_reason": "Resigned"}}, version=""
    )["version"]
    accountant.refused("change_status", month=month, action="approve", version=version)
    accountant.refused("save_firm", firm={"firm_name": "X"}, month=month)
    accountant.refused("remove_employee", employee=person, month=month)
    # Nor by going around the screens
    path = f"/api/resource/SaralPay%20Pay%20Run/{month}"
    assert accountant.request(path, {"status": "Approved"}, "PUT")[0] >= 400
    assert accountant.ok("get_state", month=month)["status"] == "Draft"


def test_approve_lock_pay_and_history(owner, accountant, month):
    person = add_person(owner, month)
    state = owner.ok(
        "save_entries",
        month=month,
        entries={person: {"bonus": 500, "leaving_reason": "Resigned"}},
        version="",
    )
    if any(w["blocking"] for s in state["result"]["payslips"] for w in s["warnings"]):
        owner.refused(
            "change_status", "Fix the marked", month=month, action="approve", version=state["version"]
        )
        prepare(owner, month)
    owner.refused("files", "Approve", month=month)

    state = owner.ok("change_status", month=month, action="approve", version=state["version"])
    assert state["status"] == "Approved"
    slip = next(s for s in state["result"]["payslips"] if s["id"] == person)
    owner.refused("save_entries", "locked", month=month, entries={}, version=state["version"])

    # Locked against Frappe's own API too, even for the admin
    path = f"/api/resource/SaralPay%20Pay%20Run/{month}"
    for change in ({"entries": []}, {"status": "Draft"}, {"result": "{}"}, {"approved_by": "Guest"}):
        assert owner.request(path, change, "PUT")[0] >= 400, change
    assert owner.request(path, method="DELETE")[0] >= 400

    # Later changes to the employee leave the approved payslip alone
    owner.ok("save_employee", employee={"id": person, "basic": 99000}, month=month)
    after = owner.ok("get_state", month=month)
    assert next(s for s in after["result"]["payslips"] if s["id"] == person) == slip

    status, content = owner.request(f"/api/method/saralpay.api.files?month={quote(month)}")
    names = zipfile.ZipFile(io.BytesIO(content)).namelist()
    assert status == 200 and f"epf-ecr-{month}.txt" in names and f"payslips/{month}-{person}.html" in names
    assert "Test Person" in accountant.ok("payslip", month=month, employee=person)

    state = owner.ok("change_status", month=month, action="mark_paid", version=after["version"])
    assert state["status"] == "Paid"
    left = next(p for p in state["employees"] if p["id"] == person)["advance_outstanding"]
    assert left == 0  # all of it, because this was their last month
    owner.refused("change_status", month=month, action="mark_paid", version=state["version"])
    owner.refused("change_status", month=month, action="return_to_draft", version=state["version"])
    owner.refused("remove_employee", "approved pay run", employee=person, month=month)

    state = accountant.ok(
        "save_challans",
        month=month,
        challans={"epf_challan": "TRRN1", "esic_challan": "C1", "status": "Paid"},
    )
    assert (state["epf_challan"], state["esic_challan"]) == ("TRRN1", "C1")
    assert [(e["who"], e["to"]) for e in state["history"]] == [
        ("Owner", "Paid"),
        ("Owner", "Approved"),
    ]


def test_reopen_returns_to_an_editable_draft(owner, month):
    person = add_person(owner, month)
    prepare(owner, month)
    state = owner.ok(
        "save_entries", month=month, entries={person: {"bonus": 1, "leaving_reason": "Resigned"}}, version=""
    )
    state = owner.ok("change_status", month=month, action="approve", version=state["version"])
    state = owner.ok("change_status", month=month, action="return_to_draft", version=state["version"])
    assert state["status"] == "Draft"
    state = owner.ok(
        "save_entries",
        month=month,
        entries={person: {"bonus": 2, "leaving_reason": "Resigned"}},
        version=state["version"],
    )
    assert state["entries"][person]["bonus"] == 2


def test_bank_list_is_admin_only_and_locked_at_approval(owner, accountant, month):
    xlrd = pytest.importorskip("xlrd")
    person = add_person(
        owner, month, employee_name="Bank Person", bank_account="0099 8888 7777", ifsc="test0000009"
    )
    cash = add_person(owner, month, employee_name="Cash Person")
    prepare(owner, month)
    path = f"/api/method/saralpay.api.bank_file?month={month}"
    left = {"leaving_reason": "Resigned"}
    state = owner.ok("save_entries", month=month, entries={person: left, cash: left}, version="")
    assert ("Cash Person", "No bank account number") in [
        (u["name"], u["reason"]) for u in state["bank"]["unlisted"]
    ]
    assert owner.request(path)[0] == 417  # still a draft
    owner.refused("save_employee", "IFSC", employee={"id": person, "ifsc": "WRONG"}, month=month)

    state = owner.ok("change_status", month=month, action="approve", version=state["version"])
    # Someone changes the account after approval
    accountant.ok("save_employee", employee={"id": person, "bank_account": "666666666666"}, month=month)
    assert accountant.request(path)[0] == 403
    for who in (owner, accountant):
        raw = who.request(f"/api/resource/SaralPay%20Pay%20Run/{month}")[1].decode()
        assert "009988887777" not in raw
    assert (
        owner.request(f"/api/resource/SaralPay%20Pay%20Run/{month}", {"bank_details": "x"}, "PUT")[0] >= 400
    )

    status, content = owner.request(path)
    assert status == 200
    sheet = xlrd.open_workbook(file_contents=content).sheet_by_index(0)
    rows = [sheet.row_values(i) for i in range(1, sheet.nrows)]
    slip = next(s for s in state["result"]["payslips"] if s["id"] == person)
    assert ["009988887777", "TEST0000009", float(slip["net"])] in [r[2:5] for r in rows]
    assert round(sum(r[4] for r in rows), 2) == float(state["bank"]["total"])
    owner.ok("change_status", month=month, action="return_to_draft", version=state["version"])


def test_esic_leaver_is_reported_the_month_after(owner, month):
    xlrd = pytest.importorskip("xlrd")
    after = month_after(month)
    person = add_person(owner, month, employee_name="Leaver Person")
    prepare(owner, month)
    prepare(owner, after)
    assert owner.ok("get_state", month=month)["esic_leavers"] == []
    state = owner.ok("get_state", month=after)
    assert [(x["id"], x["reason"]) for x in state["esic_leavers"]] == [(person, "")]
    owner.refused(
        "change_status", "choose why they left", month=after, action="approve", version=state["version"]
    )

    saved = owner.ok(
        "save_employee", employee={"id": person, "esic_leaving_reason": "Left service"}, month=after
    )
    assert saved["esic_leavers"][0]["problems"] == []
    state = owner.ok(
        "change_status", month=after, action="approve", version=owner.ok("get_state", month=after)["version"]
    )
    content = owner.request(f"/api/method/saralpay.api.files?month={after}")[1]
    workbook = zipfile.ZipFile(io.BytesIO(content)).read(f"esic-{after}.xls")
    sheet = xlrd.open_workbook(file_contents=workbook).sheet_by_index(0)
    row = next(r for r in map(sheet.row_values, range(sheet.nrows)) if r[1] == "Leaver Person")
    assert row[2:] == ["0", "0", "2", f"28/{month[5:]}/{month[:4]}"]
    owner.ok("change_status", month=after, action="return_to_draft", version=state["version"])


def test_attendance_sets_unpaid_days_and_locks(owner, accountant, month):
    person = add_person(owner, month, employee_name="Daily Person")
    prepare(owner, month)
    marks = ["9:00-18:00", "a", "hd", "WO"]
    entry = {"attendance": marks, "unpaid_days": 9, "leaving_reason": "Resigned"}
    state = accountant.ok("save_entries", month=month, entries={person: entry}, version="")
    saved = state["entries"][person]
    assert saved["attendance"][:5] == ["09:00-18:00", "A", "HD", "WO", ""]
    assert saved["unpaid_days"] == 1.5  # from the marks, not the 9 that was sent
    assert state["attendance"][person] == {"worked": 1.5, "unmarked": 24}  # in service for 28 days
    accountant.refused(
        "save_entries", "Daily Person, 02", month=month, entries={person: {"attendance": ["P", "??"]}},
        version=state["version"],
    )  # fmt: skip
    assert "Draft: attendance" in accountant.ok("register", form="attendance", month=month)
    accountant.refused("register", "Approve", form="wages", month=month)

    state = owner.ok("change_status", month=month, action="approve", version=state["version"])
    row = json.loads(owner.request(f"/api/resource/SaralPay%20Pay%20Run/{month}")[1])["data"]["entries"]
    changed = [{**r, "attendance": '["P"]'} for r in row]
    assert owner.request(f"/api/resource/SaralPay%20Pay%20Run/{month}", {"entries": changed}, "PUT")[0] >= 400

    attendance = accountant.ok("register", form="attendance", month=month)
    assert "<td>09:00</td><td>18:00</td>" in attendance and "Draft: attendance" not in attendance
    wages = accountant.ok("register", form="wages", month=month)
    slip = next(s for s in state["result"]["payslips"] if s["id"] == person)
    assert f"{float(slip['net']):,.2f}" in wages and '<td class="n">1.5</td>' in wages
    owner.ok("change_status", month=month, action="return_to_draft", version=state["version"])


def test_employee_register_is_admin_only_and_numbers_stay_private(owner, accountant, month):
    person = add_person(
        owner, month, employee_name="Form Person", surname="Person", pan="abcde1234f", aadhaar="2345 6789 0123",
        gender="Female", nationality="Indian",
    )  # fmt: skip
    for field in ("pan", "aadhaar"):
        owner.refused("save_employee", "Enter a", employee={"id": person, field: "123"}, month=month)
    state = json.dumps(accountant.ok("get_state", month=month))
    raw = owner.request(f"/api/resource/SaralPay%20Employee/{person}")[1].decode()
    assert "234567890123" not in state + raw and "ABCDE1234F" not in state + raw
    assert accountant.call("register", form="employees", month=month)[0] == 403
    html = owner.ok("register", form="employees", month=month)
    assert "234567890123" in html and "ABCDE1234F" in html
    assert "<td>Form</td>" in html and "<td>Person</td>" in html


def test_maharashtra_deductions_and_dues(owner, accountant, month):
    person = add_person(accountant, month, gender="")
    prepare(accountant, month)
    state = accountant.ok("get_state", month=month)
    slip = next(s for s in state["result"]["payslips"] if s["id"] == person)
    assert "PT_GENDER" in {w["code"] for w in slip["warnings"] if w["blocking"]}
    owner.refused(
        "change_status", "Fix the marked items", month=month, action="approve", version=state["version"]
    )

    state = accountant.ok("save_employee", employee={"id": person, "gender": "Male"}, month=month)
    slip = next(s for s in state["result"]["payslips"] if s["id"] == person)
    tax = next(x["amount"] for x in slip["deductions"] if x["code"] == "PT")
    assert float(tax) == (300 if month.endswith("-02") else 200)
    assert "Profession Tax" in {d["name"] for d in state["result"]["dues"]}


def test_changed_bank_details_are_pointed_out(owner, accountant, month):
    following = month_after(month)
    person = add_person(
        accountant, month, left_on=f"{following}-20", bank_account="11112222", ifsc="TEST0000001"
    )
    prepare(accountant, month)
    version = owner.ok("get_state", month=month)["version"]
    version = owner.ok("change_status", month=month, action="approve", version=version)["version"]
    owner.ok("change_status", month=month, action="mark_paid", version=version)
    assert owner.ok("get_state", month=following)["bank"]["changed"] == []
    accountant.ok("save_employee", employee={"id": person, "bank_account": "99998888"}, month=following)
    assert owner.ok("get_state", month=following)["bank"]["changed"] == ["Test Person"]


def tds_of(state, person):
    slip = next(s for s in state["result"]["payslips"] if s["id"] == person)
    return float(next(x["amount"] for x in slip["deductions"] if x["code"] == "TDS"))


def test_income_tax_carries_over_and_fills_the_quarterly_worksheet(owner, accountant):
    """Two months of one quarter: the second counts what the first deducted."""
    xlrd = pytest.importorskip("xlrd")
    for _ in range(50):
        first = f"{random.randint(2040, 2098)}-{random.choice(['04', '07', '10'])}"
        second = month_after(first)
        before = f"{first[:5]}{int(first[5:]) - 1:02}"
        if not any(
            owner.ok("get_state", month=m)["version"] for m in (before, first, second, month_after(second))
        ):
            break
    person = add_person(
        accountant, first, employee_name="Tax Person", left_on="", basic=120000, advance_outstanding=0,
        advance_instalment=0, pan="ABCPE1234F", esic_covered_at_period_start="No",
    )  # fmt: skip
    prepare(accountant, first)
    state = accountant.ok("get_state", month=first)
    left = {"04": 12, "07": 9, "10": 6}[first[5:]]
    pay = 120000 * left
    due = tds_of(state, person)
    assert (due > 0) == (pay - 75000 > 1200000)
    # A declared previous employer: together a full year at 1,20,000, so 88,140 of tax
    before = {"outside_salary": 120000 * (12 - left), "outside_tds": 7345 * (12 - left)}
    state = accountant.ok("save_employee", employee={"id": person, **before}, month=first)
    assert tds_of(state, person) == 7345
    # The next month waits while this one is still a draft
    state = accountant.ok("save_entries", month=first, entries={person: {"bonus": 0}}, version="")
    ahead = accountant.ok("get_state", month=second)["result"]["payslips"]
    ahead = next(s for s in ahead if s["id"] == person)
    assert "TDS_HISTORY" in {w["code"] for w in ahead["warnings"] if w["blocking"]}
    path = f"/api/method/saralpay.api.tds_file?month={first}"
    assert accountant.request(path)[0] == 403
    assert owner.request(path)[0] == 417  # nothing approved yet

    state = owner.ok("change_status", month=first, action="approve", version=state["version"])
    assert "Income tax (TDS)" in {d["name"] for d in state["result"]["dues"]}
    owner.ok("change_status", month=first, action="mark_paid", version=state["version"])
    accountant.ok(
        "save_challans", month=first, challans={"tds_challan": "T1", "tds_deposited_on": "2026-12-05"}
    )
    # A bonus next month is spread over the months left, on top of what was already deducted
    state = accountant.ok("save_entries", month=second, entries={person: {"bonus": 60000}}, version="")
    extra = 60000 * 0.15 * 1.04
    assert tds_of(state, person) == round(7345 + extra / (left - 1))

    # The details belong to one tax year
    after_year = f"{int(first[:4]) + 1}-04"
    saved = next(p for p in owner.ok("get_state", month=after_year)["employees"] if p["id"] == person)
    assert saved["outside_salary"] == 0

    status, content = owner.request(path)
    assert status == 200
    book = xlrd.open_workbook(file_contents=content)
    sheet = book.sheet_by_index(0)
    row = next(r for r in map(sheet.row_values, range(1, sheet.nrows)) if r[4] == person)
    assert row[1:4] == ["T1", "ABCPE1234F", "Tax Person"]
    assert row[8:13] == [120000.0, 7345.0, "Yes", 7345.0, "05/12/2026"]
    assert any("not approved" in str(v) for v in book.sheet_by_index(1).col_values(0))
    owner.ok("save_employee", employee={"id": person, "left_on": f"{second}-28"}, month=second)


def test_final_settlement(owner, accountant, month):
    xlrd = pytest.importorskip("xlrd")
    year, number = month.split("-")
    person = add_person(
        accountant, month, employee_name="Going Person", joined_on=f"{int(year) - 7}-{number}-01", basic=26000,
        bank_account="121212121212", ifsc="TEST0000001",
    )  # fmt: skip
    prepare(accountant, month)
    state = accountant.ok("get_state", month=month)

    def slip():
        return next(s for s in state["result"]["payslips"] if s["id"] == person)

    assert "SETTLEMENT_REASON" in {w["code"] for w in slip()["warnings"] if w["blocking"]}
    owner.refused("change_status", "Fix the marked", month=month, action="approve", version=state["version"])

    entry = {"leaving_reason": "Resigned", "leave_days": 10}
    state = accountant.ok("save_entries", month=month, entries={person: entry}, version=state["version"])
    lines = {x["code"]: float(x["amount"]) for x in slip()["earnings"]}
    assert (lines["LEAVE"], lines["GRATUITY"]) == (10000, 105000)  # 1,000 a day; 15 days for 7 years
    draft = accountant.ok("settlement", month=month, employee=person)
    assert "Draft" in draft and "1,05,000" in draft

    # Paid early in part: the bank list has the rest
    entry |= {"settled_amount": 20000, "settled_on": f"{month}-28"}
    state = accountant.ok("save_entries", month=month, entries={person: entry}, version=state["version"])
    assert state["entries"][person]["settled_on"] == f"{month}-28"
    state = owner.ok("change_status", month=month, action="approve", version=state["version"])
    rest = round(float(slip()["net"]) - 20000, 2)
    content = owner.request(f"/api/method/saralpay.api.bank_file?month={month}")[1]
    sheet = xlrd.open_workbook(file_contents=content).sheet_by_index(0)
    assert ["Going Person", rest] in [[r[1], r[4]] for r in map(sheet.row_values, range(1, sheet.nrows))]
    names = zipfile.ZipFile(
        io.BytesIO(owner.request(f"/api/method/saralpay.api.files?month={month}")[1])
    ).namelist()
    assert f"settlements/{month}-{person}.html" in names
    assert "Draft" not in accountant.ok("settlement", month=month, employee=person)

    run = f"/api/resource/SaralPay%20Pay%20Run/{month}"
    rows = json.loads(owner.request(run)[1])["data"]["entries"]
    assert owner.request(run, {"entries": [{**x, "leave_days": 99} for x in rows]}, "PUT")[0] >= 400
    others = [s["id"] for s in state["result"]["payslips"] if "settlement" not in s]
    accountant.refused("settlement", "does not leave", month=month, employee=others[0])
    assert Person().call("settlement", month=month, employee=person)[0] == 403
    owner.ok("change_status", month=month, action="return_to_draft", version=state["version"])
    owner.ok("save_employee", employee={"id": person, "joined_on": f"{month}-01"}, month=month)


def test_accountant_cannot_export_or_reach_secrets(accountant):
    form = {"doctype": "SaralPay Employee", "file_format_type": "CSV", "fields": '["name"]', "title": "x"}
    assert accountant.request("/api/method/frappe.desk.reportview.export_query", form)[0] == 403
    employee = json.loads(accountant.request("/api/resource/SaralPay%20Employee")[1])["data"][0]["name"]
    secret = {"doctype": "SaralPay Employee", "name": employee, "fieldname": "bank_account"}
    assert accountant.request("/api/method/frappe.client.get_password", secret)[0] == 403
    for path in ("Access%20Log", "Error%20Log", "System%20Settings/System%20Settings"):
        assert accountant.request(f"/api/resource/{path}")[0] == 403


def test_saving_needs_the_csrf_token(passwords):
    person = Person("accountant@example.com", passwords["ACCOUNTANT_PASSWORD"])
    person.token = ""
    assert person.call("save_entries", month="2026-10", entries={})[0] == 400


def people(who, method, **data):
    status, body = who.request(f"/api/method/saralpay.people.{method}", data)
    return status, json.loads(body)


def sign_up(email):
    data = {"email": email, "full_name": "Siobhan O'Brien", "redirect_to": ""}
    return Person().request("/api/method/frappe.core.doctype.user.user.sign_up", data)


def test_new_person_signs_up_and_waits_for_an_admin(owner, accountant):
    email, password = f"new{random.randint(10**8, 10**9)}@example.com", "Correct-horse-battery-7"
    status, body = sign_up(email)
    assert status == 200 and json.loads(body)["message"][0] == 1
    assert "cannot send real email yet" in json.loads(body)["message"][1]  # the tests use the test inbox
    assert sign_up(email)[1] == body  # does not reveal that the account exists

    def unconfirmed():
        return next(a for a in people(owner, "accounts")[1]["message"] if a["id"] == email)

    assert unconfirmed()["name"] == "Siobhan O'Brien" and not unconfirmed()["confirmed"]
    key = re.search(r"update-password\?key=(\w+)", newest_email(email, ""))[1]
    newcomer = Person()
    answer = newcomer.request(
        "/api/method/frappe.core.doctype.user.user.update_password", {"key": key, "new_password": password}
    )
    assert answer[0] == 200 and "http" not in json.loads(answer[1])["message"], answer
    page = newcomer.request("/saralpay")[1].decode()
    assert "waiting for approval" in page and "csrf_token" not in page
    assert newcomer.request("/api/method/saralpay.api.get_state?month=2026-12")[0] == 403
    leaving = Person(None)
    leaving.opener = newcomer.opener
    leaving.token = re.search(r'data-token="(\w+)"', page)[1]  # the page's Sign out button uses this
    assert newcomer.request("/api/resource/SaralPay%20Employee")[0] == 403

    assert people(accountant, "accounts")[0] == 403
    assert people(accountant, "set_access", user=email, access="Admin")[0] == 403
    account = next(a for a in people(owner, "accounts")[1]["message"] if a["id"] == email)
    assert account["access"] == "" and account["confirmed"]
    assert people(owner, "set_access", user=email, access="Accountant")[0] == 200
    assert "approved" in newest_email(email, "You can now use SaralPay")

    assert leaving.request("/api/method/logout", {})[0] == 200
    assert "waiting for approval" not in newcomer.request("/saralpay")[1].decode()

    approved = Person(email, password)  # asks for a code now
    assert approved.ok("get_state", month="2026-12")["user"]["is_admin"] is False
    assert people(approved, "profile")[1]["message"]["two_step"] is True
    assert people(approved, "save_name", name="Renamed Person")[1]["message"]["name"] == "Renamed Person"
    assert people(approved, "change_password", old="wrong", new=password + "x")[0] != 200
    other_device = Person(email, password)
    assert people(approved, "change_password", old=password, new=password + "x")[0] == 200
    assert other_device.call("get_state", month="2026-12")[0] in (401, 403)

    approved = Person(email, password + "x")
    assert people(owner, "set_enabled", user=email, enabled=False)[0] == 200
    assert approved.call("get_state", month="2026-12")[0] in (401, 403)
    assert Person().request("/api/method/login", {"usr": email, "pwd": password + "x"})[0] == 401


def test_admin_invites_but_cannot_change_own_or_server_accounts(owner):
    email = f"invited{random.randint(10**8, 10**9)}@example.com"
    assert people(owner, "invite", email=email, full_name="Invited", access="Owner")[0] == 417
    assert people(owner, "invite", email=email, full_name="Invited", access="Accountant")[0] == 200
    assert "update-password?key=" in newest_email(email, "")
    assert people(owner, "invite", email=email, full_name="Invited", access="Accountant")[0] == 417
    first = re.search(r"key=(\w+)", newest_email(email, "Set your SaralPay password"))[1]
    assert people(owner, "send_link", user=email)[0] == 200
    for _ in range(20):
        second = re.search(r"key=(\w+)", newest_email(email, "Set your SaralPay password"))[1]
        if second != first:
            break
        time.sleep(0.5)
    path = "/api/method/frappe.core.doctype.user.user.update_password"
    password = {"new_password": "Correct-horse-battery-7"}
    Person().request(path, {"key": first, **password})
    assert not next(a for a in people(owner, "accounts")[1]["message"] if a["id"] == email)["confirmed"]
    assert Person().request(path, {"key": second, **password})[0] == 200
    assert people(owner, "send_link", user=email)[0] == 417  # they have a password now
    assert people(owner, "send_link", user="Administrator")[0] == 417
    assert people(owner, "invite", email="x" + email, full_name="<b>x</b>", access="Accountant")[0] == 417
    assert people(owner, "set_access", user="owner@example.com", access="Accountant")[0] == 417
    assert people(owner, "set_enabled", user="Administrator", enabled=False)[0] == 417
    people(owner, "set_enabled", user=email, enabled=False)


def test_wrong_code_is_refused(passwords):
    person = Person()
    details = {"usr": "owner@example.com", "pwd": passwords["OWNER_PASSWORD"]}
    first = json.loads(person.request("/api/method/login", details)[1])
    assert person.request("/api/method/login", {"otp": "000000", "tmp_id": first["tmp_id"]})[0] == 401
    assert person.request("/api/method/saralpay.api.get_state?month=2026-12")[0] == 403


def import_file(who, method, name, content, month):
    data = {"name": name, "content": base64.b64encode(content).decode(), "month": month}
    status, body = who.request(f"/api/method/saralpay.imports.{method}", data)
    return status, json.loads(body)


def csv_file(*lines):
    return "\n".join(lines).encode()


def test_import_shows_every_mistake_and_saves_nothing(accountant, month):
    before = len(accountant.ok("get_state", month=month)["employees"])
    content = csv_file(
        "Name,Basic Salary,DOJ,UAN,Gender,IFSC,Bank Account,Shoe size",
        f"Right Person {month},20000,01/02/2024,,F,,,7",
        "No Pay,,31/02/2024,123,x,WRONG,1.00012E+11,8",
        "Bad Branch,15000,,,,WRONG,,9",
        f"right person {month},9000,,,,,,9",
        ",5000,,,,,,",
        "Imran Shaikh,6000,,,,,,",
    )
    status, body = import_file(accountant, "check", "people.csv", content, month)
    assert status == 200, body
    answer = body["message"]
    right, no_pay, branch, twin, nameless, known = [" ".join(r["problems"]) for r in answer["rows"]]
    assert right == "" and answer["rows"][0]["joined_on"] == "2024-02-01"  # day first
    for words in (
        "Basic is missing",
        "Joined on must be a date",
        "12 digits",
        "Female, Male",
        "digits are lost",
        "IFSC",
    ):
        assert words in no_pay
    assert "IFSC" in branch and "same person as row 2" in twin
    assert nameless == "Full name is missing." and "Already in SaralPay" in known
    assert answer["ignored"] == ["Shoe size"] and answer["wrong"] == 5

    status, body = import_file(accountant, "save", "people.csv", content, month)
    assert status == 417 and "Nobody was added" in str(body)
    assert len(accountant.ok("get_state", month=month)["employees"]) == before


def test_import_from_the_template(accountant, month):
    openpyxl = pytest.importorskip("openpyxl")
    status, empty = accountant.request("/api/method/saralpay.imports.template?month=")
    assert status == 200
    book = openpyxl.load_workbook(io.BytesIO(empty))
    sheet = book["Employees"]
    column = {cell.value: cell.column for cell in sheet[1]}
    number = str(random.randint(10**9, 10**10 - 1))
    person = {
        "Full name": f"Template Person {number}", "Basic": "₹ 1,20,000.50", "HRA": 5000, "UAN": int("10" + number),
        "Joined on": datetime(int(month[:4]), int(month[5:]), 1), "Last working day": f"28/{month[5:]}/{month[:4]}",
        "Bank account number": "000123456789", "IFSC": "test0000001", "PAN": "abcpe1234f", "EPF member": "no",
        "Taxable pay this tax year not in SaralPay": 100000,
    }  # fmt: skip
    for heading, value in person.items():
        sheet.cell(2, column[heading], value)
    saved = io.BytesIO()
    book.save(saved)
    status, body = import_file(accountant, "check", "people.xlsx", saved.getvalue(), month)
    assert status == 200 and body["message"]["wrong"] == 0, body
    status, body = import_file(accountant, "save", "people.xlsx", saved.getvalue(), month)
    assert status == 200, body
    added = next(p for p in body["message"]["employees"] if p["employee_name"] == person["Full name"])
    assert (added["basic"], added["uan"], added["ifsc"]) == (120000.5, "10" + number, "TEST0000001")
    assert (added["bank_last4"], added["pan_last4"]) == ("6789", "234F")
    assert (added["epf_member"], added["eps_member"], added["outside_salary"]) == (0, 1, 100000)
    again = import_file(accountant, "check", "people.xlsx", saved.getvalue(), month)[1]["message"]
    assert "Already in SaralPay" in again["rows"][0]["problems"][0]

    # A formula that Excel never worked out, and a number too long for Excel
    sheet.cell(2, column["Basic"], "=1+1")
    sheet.cell(2, column["Bank account number"], 1234567890123456789)
    saved = io.BytesIO()
    book.save(saved)
    problems = import_file(accountant, "check", "people.xlsx", saved.getvalue(), month)[1]["message"]["rows"][
        0
    ]
    assert "Excel error" in str(problems) and "too long for an Excel number" in str(problems)


def test_import_refuses_other_files(owner, month):
    for name, content, text in (
        ("people.xls", b"x", "save an older"),
        ("people.xlsx", b"not excel", "cannot be read"),
        ("people.csv", b"Name,Town\nA,B", "missing: basic"),
        ("people.csv", b"Name,Basic,Employee name\nA,1,B", "two columns"),
        ("people.csv", b"Name,Basic", "no employees"),
        ("people.csv", b"Name,Basic\n" + b"A,1\n" * 501, "more than 500"),
    ):
        status, body = import_file(owner, "check", name, content, month)
        assert status == 417 and text in str(body).lower(), (name, body)
    assert import_file(Person(), "check", "people.csv", b"Name,Basic\nA,1", month)[0] == 403
