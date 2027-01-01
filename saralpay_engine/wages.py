"""Statutory wages: pay that counts, plus exclusions above the 50% limit."""

from collections.abc import Callable, Iterable
from datetime import date
from decimal import Decimal

from .models import Line, PayItem, Treatment
from .money import ZERO, inr, percent, to_paisa
from .rules import rule_on


def statutory_wages(
    items: Iterable[PayItem], on: date, employer_pf: Callable[[Decimal], Decimal] | None = None
) -> Line:
    """employer_pf gives the employer's PF and pension share for a wage.

    That share is itself an excluded payment, clause (c) of the definition, so it counts in the 50% test.
    The base of the line is the pay itself, without the share.
    """
    items = tuple(items)
    rule = rule_on("wages", on)
    counted = sum((i.amount for i in items if i.treatment is Treatment.WAGES), ZERO)
    excluded = sum((i.amount for i in items if i.treatment is Treatment.EXCLUDED), ZERO)
    total = counted + excluded
    limit = rule.amount("excluded_limit")

    def excess(share: Decimal) -> Decimal:
        return max(ZERO, to_paisa(excluded + share - (total + share) * limit))

    share, wages = ZERO, counted + excess(ZERO)
    # The share depends on the wages and the wages on the share. Both only rise, so this settles quickly.
    while employer_pf and wages > 0 and (new := employer_pf(wages)) != share:
        share, wages = new, counted + excess(new)

    extra = wages - counted
    why = f"{inr(counted)} of pay counts as wages."
    if extra:
        with_share = f" and the employer's PF share of {inr(share)}" if share else ""
        why += (
            f" Excluded pay of {inr(excluded)}{with_share} is more than {percent(limit)} of"
            f" {inr(total + share)}, so the excess {inr(extra)} also counts."
        )
    return Line("WAGES", "Statutory wages", wages, why, base=total, rule_ids=(rule.id,))
