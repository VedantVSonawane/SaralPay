"""List of salary transfers for the firm to enter or upload at its own bank. SaralPay never moves money."""

import io
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from decimal import Decimal

from .models import Period
from .money import ZERO

HEADINGS = ("Sr no", "Name", "Account number", "IFSC", "Amount", "Remark")


@dataclass(frozen=True)
class BankAccount:
    number: str = field(repr=False)
    ifsc: str


@dataclass(frozen=True)
class Payment:
    name: str
    account: BankAccount
    amount: Decimal


@dataclass(frozen=True)
class Unlisted:
    """Someone with pay due who must be paid another way, and why."""

    name: str
    amount: Decimal
    reason: str


@dataclass(frozen=True)
class BankList:
    payments: tuple[Payment, ...]
    unlisted: tuple[Unlisted, ...]
    checks: tuple[str, ...]

    @property
    def total(self) -> Decimal:
        return sum((p.amount for p in self.payments), ZERO)


def account_problem(account: BankAccount | None) -> str:
    if not account or not account.number:
        return "No bank account number"
    if not re.fullmatch(r"[A-Za-z0-9]{6,20}", account.number):
        return "Bank account number is not valid"
    if not account.ifsc:
        return "No IFSC"
    if not re.fullmatch(r"[A-Z]{4}0[A-Z0-9]{6}", account.ifsc):
        return "IFSC is not valid"
    return ""


def bank_list(pay: Iterable[tuple[str, str, Decimal]], accounts: Mapping[str, BankAccount]) -> BankList:
    """`pay` is (employee ID, name, net pay). Everyone with pay due is either listed or explained."""
    payments, unlisted = [], []
    for employee_id, name, net in pay:
        if net <= 0:
            continue
        account = accounts.get(employee_id)
        if problem := account_problem(account):
            unlisted.append(Unlisted(name, net, problem))
        else:
            payments.append(Payment(name, account, net))
    sharing: dict[tuple[str, str], list[str]] = {}
    for p in payments:
        sharing.setdefault((p.account.ifsc, p.account.number), []).append(p.name)
    checks = tuple(
        f"{' and '.join(names)} have the same bank account. Check that this is right."
        for names in sharing.values()
        if len(names) > 1
    )
    return BankList(tuple(payments), tuple(unlisted), checks)


def bank_xls(listed: BankList, period: Period) -> bytes:
    """Account numbers are text cells, because Excel drops leading zeros and rounds long numbers."""
    import xlwt

    text, money = xlwt.easyxf(num_format_str="@"), xlwt.easyxf(num_format_str="0.00")
    remark = f"Salary {period.start:%b %Y}"
    book = xlwt.Workbook(encoding="utf-8")
    sheet = book.add_sheet("Payments")
    for c, heading in enumerate(HEADINGS):
        sheet.write(0, c, heading, text)
    for r, p in enumerate(listed.payments, 1):
        sheet.write(r, 0, r)
        for c, value in ((1, p.name), (2, p.account.number), (3, p.account.ifsc), (5, remark)):
            sheet.write(r, c, value, text)
        sheet.write(r, 4, p.amount, money)
    if listed.unlisted:
        sheet = book.add_sheet("Pay another way")
        for c, heading in enumerate(("Name", "Amount", "Reason")):
            sheet.write(0, c, heading, text)
        for r, u in enumerate(listed.unlisted, 1):
            sheet.write(r, 0, u.name, text)
            sheet.write(r, 1, u.amount, money)
            sheet.write(r, 2, u.reason, text)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()
