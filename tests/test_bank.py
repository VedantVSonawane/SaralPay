from decimal import Decimal

import pytest

from saralpay_engine import Period
from saralpay_engine.bank import BankAccount, bank_list, bank_xls

GOOD = BankAccount("000000001234", "TEST0000001")


def test_everyone_with_pay_is_listed_or_explained():
    pay = [("A", "Asha", Decimal("100.50")), ("B", "Babu", Decimal(200)), ("C", "Chitra", Decimal(0))]
    listed = bank_list(pay, {"A": GOOD})
    assert [(p.name, p.amount) for p in listed.payments] == [("Asha", Decimal("100.50"))]
    assert [(u.name, u.amount, u.reason) for u in listed.unlisted] == [
        ("Babu", 200, "No bank account number")
    ]
    assert listed.total == Decimal("100.50")


@pytest.mark.parametrize(
    "number,ifsc,reason",
    [
        ("", "TEST0000001", "No bank account number"),
        ("12 34", "TEST0000001", "Bank account number is not valid"),
        ("000000001234", "", "No IFSC"),
        ("000000001234", "TEST1000001", "IFSC is not valid"),
    ],
)
def test_bad_bank_details_are_left_out(number, ifsc, reason):
    listed = bank_list([("A", "Asha", Decimal(1))], {"A": BankAccount(number, ifsc)})
    assert not listed.payments and listed.unlisted[0].reason == reason


def test_shared_account_is_pointed_out():
    listed = bank_list([("A", "Asha", Decimal(1)), ("B", "Babu", Decimal(1))], {"A": GOOD, "B": GOOD})
    assert len(listed.payments) == 2 and "Asha and Babu" in listed.checks[0]


def test_excel_file():
    xlrd = pytest.importorskip("xlrd")
    pay = [("A", "Asha", Decimal("100.50")), ("B", "Babu", Decimal(200))]
    book = xlrd.open_workbook(file_contents=bank_xls(bank_list(pay, {"A": GOOD}), Period(2026, 10)))
    sheet = book.sheet_by_index(0)
    # The account number is text, so its leading zeros survive
    assert sheet.row_values(1) == [1, "Asha", "000000001234", "TEST0000001", 100.5, "Salary Oct 2026"]
    assert book.sheet_by_name("Pay another way").row_values(1) == ["Babu", 200, "No bank account number"]


def test_account_number_stays_out_of_logs():
    assert "1234" not in repr(GOOD)
