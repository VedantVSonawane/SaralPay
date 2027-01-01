"""Filing files and payslips. Expected figures are worked by hand."""

from dataclasses import replace
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
import xlrd

from saralpay_engine import Employee, EsicLeaver, Firm, MonthInput, PayItem, Period, calculate_run
from saralpay_engine.__main__ import load_run
from saralpay_engine.filing import FilingError, due_date, ecr_text, esic_rows, esic_xls, summary_text
from saralpay_engine.output import build_files, write_files
from saralpay_engine.payslip import payslip_html

SAMPLES = Path(__file__).parent.parent / "sample"
ISSUED = date(2026, 10, 31)


def sample(name="october-2026"):
    return load_run((SAMPLES / f"{name}.json").read_text(encoding="utf-8"))


def one(period=(2026, 10), leavers=(), firm=None, **kw):
    month = MonthInput(**{k: kw.pop(k) for k in ("unpaid_days", "esic_zero_days_reason") if k in kw})
    fields = {
        "id": "E1",
        "name": "Test Person",
        "salary": (PayItem("Basic", "20000", "wages", "basic"),),
        "date_of_birth": date(1990, 1, 1),
        "uan": "100000000001",
        "esic_number": "1000000001",
    }
    person = Employee(**{**fields, **kw})
    return calculate_run(firm or Firm("F", 25), [person], {person.id: month}, Period(*period), leavers)


def test_ecr_lines():
    # Asha: 12% of 20000 = 2400; 8.33% = 1666; difference 734
    # Ravi: capped at 25000 = 3000, 2083, 917
    # Imran: basic 9300*29.5/31 = 8850, HRA 5900; 12% = 1062; 8.33% = 737.21; difference 325
    assert ecr_text(sample()).split("\r\n") == [
        "100000000001#~#ASHA PATIL#~#20000#~#20000#~#20000#~#20000#~#2400#~#1666#~#734#~#0#~#0",
        "100000000002#~#RAVI KUMAR#~#42000#~#25000#~#25000#~#25000#~#3000#~#2083#~#917#~#0#~#0",
        "100000000003#~#IMRAN SHAIKH#~#14750#~#8850#~#8850#~#8850#~#1062#~#737#~#325#~#1#~#0",
    ]


def test_ecr_keeps_a_member_with_no_pay():
    line = ecr_text(one(unpaid_days="31"))
    assert line == "100000000001#~#TEST PERSON#~#0#~#0#~#0#~#0#~#0#~#0#~#0#~#31#~#0"


def test_ecr_refuses_and_lists_every_problem():
    with pytest.raises(FilingError) as error:
        ecr_text(one(uan="", date_of_birth=None, name="आशा"))
    assert len(error.value.problems) == 3
    with pytest.raises(FilingError, match="English letters"):
        ecr_text(one(name="A#~#B"))
    with pytest.raises(FilingError, match="no EPF members"):
        ecr_text(one(epf_member=False))


def test_duplicate_numbers_are_refused():
    run = one()
    twice = replace(run, payslips=run.payslips * 2)
    with pytest.raises(FilingError, match="same UAN"):
        ecr_text(twice)
    with pytest.raises(FilingError, match="appears twice"):
        esic_rows(twice)


def test_esic_rows():
    # Ravi is above the ceiling. 29.5 days is rounded up to 30.
    assert esic_rows(sample()) == [
        ("1000000001", "Asha Patil", "31", "20000", "0", ""),
        ("1000000003", "Imran Shaikh", "30", "8850", "0", ""),
        ("1000000009", "Kiran More", "0", "0", "2", "12/09/2026"),
    ]


def test_esic_file_is_xls_with_only_text_cells():
    content = esic_xls(sample())
    assert content.startswith(bytes.fromhex("d0cf11e0a1b11ae1"))  # Excel 97-2003
    sheet = xlrd.open_workbook(file_contents=content).sheet_by_index(0)
    assert (sheet.nrows, sheet.ncols) == (4, 6)
    assert sheet.row_values(1) == ["1000000001", "Asha Patil", "31", "20000", "0", ""]
    kinds = {cell.ctype for r in range(4) for cell in sheet.row(r)}
    assert kinds <= {xlrd.XL_CELL_TEXT, xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK}


def test_esic_zero_days_need_a_reason():
    with pytest.raises(FilingError, match="reason code"):
        esic_rows(one(unpaid_days="31"))
    with pytest.raises(FilingError, match="reason code"):
        esic_rows(one(unpaid_days="31", esic_zero_days_reason=2))  # a leaving code
    assert esic_rows(one(unpaid_days="31", esic_zero_days_reason=1))[0][2:] == ("0", "0", "1", "")


@pytest.mark.parametrize(
    "period,reason,last_day,message",
    [
        ((2026, 11), 4, date(2026, 10, 31), "April or October"),
        ((2026, 10), 2, date(2026, 10, 5), "next month"),
        ((2026, 10), 1, date(2026, 9, 5), "not a leaving reason"),
    ],
)
def test_esic_leaver_rules(period, reason, last_day, message):
    with pytest.raises(FilingError, match=message):
        esic_rows(one(period, [EsicLeaver("Old Hand", "1000000002", reason, last_day)]))


def test_esic_names_are_cleaned_or_refused():
    assert esic_rows(one(name="R. D'Souza"))[0][1] == "R D Souza"
    with pytest.raises(FilingError, match="English letters"):
        esic_rows(one(name="Test 2"))


def test_esic_amounts_match_the_reported_whole_rupee_wages():
    # 10000.08 is reported as 10000, and 0.75% of that is exactly 75, not 76
    run = one(salary=(PayItem("Basic", "10000.08", "wages"),))
    assert esic_rows(run)[0][3] == "10000"
    assert [d.amount for d in run.payslips[0].deductions if d.code == "ESIC_EE"] == [75]


def test_summary_totals():
    text = " ".join(summary_text(sample()).split())
    # A/c 1: 2400+3000+1062 + 734+917+325 = 8438. Pension: 1666+2083+737 = 4486
    # EDLI: 0.5% of 53850 = 269. Admin: minimum 500. Employer ESIC: 3.25% of 28850 = 937.63, up to 938
    for expected in ("(A/c 1) ₹8,438", "(A/c 2) ₹500", "(A/c 10) ₹4,486", "(A/c 21) ₹269",
                     "EPF total ₹13,693", "employees ₹217", "employer ₹938", "ESIC total ₹1,155",
                     "due by 15 November 2026"):  # fmt: skip
        assert expected in text


def test_december_is_due_in_january():
    assert due_date(one((2026, 12))) == date(2027, 1, 15)


def test_payslip_has_every_form_v_item_and_explanations():
    run = sample()
    page = payslip_html(run, run.payslips[0], ISSUED)
    for number in range(1, 13):
        assert f">{number}. " in page
    for text in ("Asha Patil", "100000000001", "₹16,450", "31 Oct 2026", "12% of ₹20,000"):
        assert text in page  # net: 20000 - 2400 - 150 - 1000
    assert "ending 1234" in page and "000000001234" not in page


def test_payslip_escapes_names():
    run = one(name="<script>x</script>")
    page = payslip_html(run, run.payslips[0], ISSUED)
    assert "<script>" not in page


def test_blocked_filing_still_gives_payslips():
    files, blocked = build_files(sample("september-2026"), ISSUED)
    assert len([f for f in files if f.startswith("payslips/")]) == 3
    assert "epf-ecr-2026-09.txt" not in files and "esic-2026-09.xls" in files
    assert len(blocked) == 1 and "Imran Shaikh: UAN" in blocked[0]


def test_unregistered_firm_gets_no_filing_files():
    files, blocked = build_files(one(firm=Firm("F", 5, epf_registered=False, esic_registered=False)), ISSUED)
    assert sorted(files) == ["contributions-2026-10.txt", "payslips/2026-10-E1.html"]
    assert not blocked


def test_files_are_written_only_to_an_empty_folder():
    files, _ = build_files(sample(), ISSUED)
    with TemporaryDirectory() as folder:
        out = Path(folder) / "out"
        write_files(out, files)
        assert len([p for p in out.rglob("*") if p.is_file()]) == 6
        with pytest.raises(FileExistsError):
            write_files(out, files)


def test_unsafe_employee_id_is_refused():
    with pytest.raises(ValueError, match="letters"):
        build_files(one(id="../x"), ISSUED)


def test_personal_numbers_stay_out_of_logs():
    shown = repr(one(bank_account="999988887777"))
    for secret in ("100000000001", "1000000001", "999988887777", "1990"):
        assert secret not in shown
