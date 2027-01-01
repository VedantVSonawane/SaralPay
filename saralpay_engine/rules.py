"""Statutory rules are dated records in the rules folder, never constants in code."""

import json
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from functools import cache
from importlib.resources import files


class RuleNotFound(ValueError):
    pass


@dataclass(frozen=True)
class Rule:
    id: str
    effective_from: date
    source: str
    status: str
    values: dict

    def amount(self, key: str) -> Decimal:
        return Decimal(self.values[key])


@cache
def load_rules() -> dict[str, tuple[Rule, ...]]:
    raw = {}
    for name in ("india", "income_tax", "maharashtra"):
        raw |= json.loads(files(__package__).joinpath(f"rules/{name}.json").read_text(encoding="utf-8"))
    meta = ("id", "effective_from", "source", "status")
    return {
        family: tuple(
            sorted(
                (
                    Rule(
                        id=row["id"],
                        effective_from=date.fromisoformat(row["effective_from"]),
                        source=row["source"],
                        status=row["status"],
                        values={k: v for k, v in row.items() if k not in meta},
                    )
                    for row in rows
                ),
                key=lambda rule: rule.effective_from,
            )
        )
        for family, rows in raw.items()
    }


def rule_on(family: str, day: date) -> Rule:
    for rule in reversed(load_rules()[family]):
        if rule.effective_from <= day:
            return rule
    raise RuleNotFound(f"No {family} rule is recorded for {day:%d %b %Y}")


def rule_days(family: str, start: date, end: date) -> list[tuple[Rule, int]]:
    """Rules in force from start to end inclusive, with the days each one covers."""
    spans: list[tuple[Rule, int]] = []
    day = start
    while day <= end:
        rule = rule_on(family, day)
        later = [r.effective_from for r in load_rules()[family] if r.effective_from > day]
        last = min([end, *(d - timedelta(days=1) for d in later)])
        spans.append((rule, (last - day).days + 1))
        day = last + timedelta(days=1)
    return spans
