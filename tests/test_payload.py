"""JSON in and out of the engine, as the Frappe app uses it."""

import json
from pathlib import Path

import pytest

from saralpay_engine.payload import load_run, parse_json, run_from_dict, run_to_dict

SAMPLES = Path(__file__).parent.parent / "sample"


def sample(name="october-2026"):
    return (SAMPLES / f"{name}.json").read_text(encoding="utf-8")


def test_results_as_json():
    data = json.loads(json.dumps(run_to_dict(load_run(sample()))))
    asha = data["payslips"][0]
    assert (asha["net"], asha["deductions"][0]["amount"]) == ("16450.00", "2400")
    assert asha["deductions"][0]["rules"][0] in data["rules"]
    # Employer: EPF 2400+3000+1062, EDLI 269, admin 500, ESIC 938
    assert data["totals"] == {"gross": "76750.00", "deducted": "7679", "net": "69071.00", "employer": "8169"}
    assert data["filing_problems"] == [] and data["due_date"] == "2026-11-15"


def test_problems_are_included():
    data = run_to_dict(load_run(sample("september-2026")))
    assert any("Imran Shaikh: UAN" in p for p in data["filing_problems"])
    assert any(w["blocking"] for w in data["payslips"][2]["warnings"])


@pytest.mark.parametrize("days,message", [("40", "unpaid days"), ("abc", "Not a number")])
def test_mistakes_get_a_clear_message(days, message):
    data = parse_json(sample())
    data["months"]["E1"]["unpaid_days"] = days
    with pytest.raises(ValueError, match=message):
        run_from_dict(data)
