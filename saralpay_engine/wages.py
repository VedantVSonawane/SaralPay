"""Statutory wages: pay that counts, plus exclusions above the 50% limit."""

from collections.abc import Iterable
from datetime import date

from .models import Line, PayItem, Treatment
from .money import ZERO, inr, percent, to_paisa
from .rules import rule_on


def statutory_wages(items: Iterable[PayItem], on: date) -> Line:
    items = tuple(items)
    rule = rule_on("wages", on)
    counted = sum((i.amount for i in items if i.treatment is Treatment.WAGES), ZERO)
    excluded = sum((i.amount for i in items if i.treatment is Treatment.EXCLUDED), ZERO)
    total = counted + excluded
    limit = rule.amount("excluded_limit")
    excess = max(ZERO, to_paisa(excluded - total * limit))
    why = f"{inr(counted)} of pay counts as wages."
    if excess:
        why += (
            f" Excluded pay of {inr(excluded)} is more than {percent(limit)} of {inr(total)},"
            f" so the excess {inr(excess)} also counts."
        )
    return Line("WAGES", "Statutory wages", counted + excess, why, base=total, rule_ids=(rule.id,))
