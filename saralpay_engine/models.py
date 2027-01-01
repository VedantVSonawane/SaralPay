"""Inputs and results of a payroll calculation."""

from calendar import monthrange
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum

from .money import ZERO, dec

MAHARASHTRA = "Maharashtra"
STATES = ("", MAHARASHTRA)  # "" means no State rules, only the national ones


class Treatment(StrEnum):
    """How a pay component counts under the Code on Wages definition."""

    WAGES = "wages"  # basic, DA, retaining allowance, and anything not specifically excluded
    EXCLUDED = "excluded"  # HRA, conveyance, overtime, commission, statutory bonus
    OUTSIDE = "outside"  # not pay for this test, such as expense reimbursement


class Head(StrEnum):
    """Where a salary component appears under "Rate of wages" on the Form V wage slip."""

    BASIC = "basic"
    DA = "da"
    ALLOWANCE = "allowance"


@dataclass(frozen=True)
class PayItem:
    name: str
    amount: Decimal
    treatment: Treatment
    head: Head = Head.ALLOWANCE

    def __post_init__(self):
        object.__setattr__(self, "amount", dec(self.amount))
        object.__setattr__(self, "treatment", Treatment(self.treatment))
        object.__setattr__(self, "head", Head(self.head))
        if self.amount < 0:
            raise ValueError(f"{self.name}: amount cannot be negative")


@dataclass(frozen=True)
class Advance:
    name: str
    outstanding: Decimal
    instalment: Decimal

    def __post_init__(self):
        for key in ("outstanding", "instalment"):
            object.__setattr__(self, key, dec(getattr(self, key)))
            if getattr(self, key) < 0:
                raise ValueError(f"{self.name}: {key} cannot be negative")


@dataclass(frozen=True)
class Employee:
    id: str
    name: str
    salary: tuple[PayItem, ...]  # full monthly amounts
    # repr=False keeps personal data out of logs and error messages.
    date_of_birth: date | None = field(default=None, repr=False)
    joined_on: date | None = None
    left_on: date | None = None
    uan: str = field(default="", repr=False)
    esic_number: str = field(default="", repr=False)
    father_or_spouse_name: str = field(default="", repr=False)
    designation: str = ""
    department: str = ""
    bank_account: str = field(default="", repr=False)
    gender: str = field(default="", repr=False)  # Profession Tax depends on it
    epf_member: bool = True
    eps_member: bool = True
    epf_on_actual_wages: bool = False
    has_disability: bool = False
    # Was this person covered when the current ESIC contribution period began
    # (1 April or 1 October)? None means not recorded.
    esic_covered_at_period_start: bool | None = None
    pt_exempt: bool = False  # such as a disability certificate; 65 and over is worked out
    lwf_excluded: bool = False  # managers, supervisors above Rs 3,500 and apprentices


@dataclass(frozen=True)
class TaxInput:
    """What the year's income tax estimate needs besides this month's pay. Amounts are for the tax year so far."""

    has_pan: bool = True
    old_regime: bool = False  # opted out of section 202(1)
    claims: Decimal = ZERO  # exemptions and deductions the firm has accepted, old regime only
    earlier_pay: Decimal = ZERO  # taxable pay in this firm's earlier pay runs
    earlier_tax: Decimal = ZERO
    earlier_profession_tax: Decimal = ZERO
    outside_pay: Decimal = ZERO  # from another employer, or this firm before it used SaralPay
    outside_tax: Decimal = ZERO
    other_income: Decimal = ZERO  # declared by the employee
    other_tax: Decimal = ZERO
    missing_months: int = 0  # worked months of this tax year with no pay recorded anywhere
    full_year: bool = False  # for trying out a salary: twelve equal months

    def __post_init__(self):
        for key, value in vars(self).items():
            if isinstance(value, (bool, int)) and not isinstance(getattr(type(self), key), Decimal):
                continue
            object.__setattr__(self, key, dec(value))
            if getattr(self, key) < 0:
                raise ValueError(f"{key} cannot be negative")


@dataclass(frozen=True)
class Settlement:
    """What the last month's pay needs when someone leaves. Used only in the month of their last working day."""

    reason: str = ""  # one of settlement.REASONS
    leave_days: Decimal = ZERO  # earned leave not taken
    paid_amount: Decimal = ZERO  # already paid, because final wages cannot wait for the month end
    paid_on: date | None = None

    def __post_init__(self):
        for key in ("leave_days", "paid_amount"):
            object.__setattr__(self, key, dec(getattr(self, key)))
            if getattr(self, key) < 0:
                raise ValueError(f"{key} cannot be negative")


@dataclass(frozen=True)
class MonthInput:
    """What changes each month for one employee."""

    unpaid_days: Decimal = ZERO
    overtime_hours: Decimal = ZERO
    extras: tuple[PayItem, ...] = ()
    advances: tuple[Advance, ...] = ()
    # ESIC's reason code, needed only when someone covered has no paid days.
    esic_zero_days_reason: int | None = None
    tax: TaxInput = TaxInput()
    settlement: Settlement | None = None

    def __post_init__(self):
        for key in ("unpaid_days", "overtime_hours"):
            object.__setattr__(self, key, dec(getattr(self, key)))
            if getattr(self, key) < 0:
                raise ValueError(f"{key} cannot be negative")


@dataclass(frozen=True)
class Firm:
    name: str
    headcount: int
    address: str = ""
    epf_registered: bool = True
    esic_registered: bool = True
    epf_rate: Decimal = Decimal("0.12")
    state: str = ""
    pt_registered: bool = False
    lwf_registered: bool = False
    deduct_tds: bool = False
    gratuity_applies: bool = False  # 10 or more people on any day of the past year
    # Overtime basis varies by State and by firm, so it is a setting.
    overtime_days_per_month: int = 26
    overtime_hours_per_day: int = 8
    overtime_multiplier: Decimal = Decimal(2)

    def __post_init__(self):
        for key in ("epf_rate", "overtime_multiplier"):
            object.__setattr__(self, key, dec(getattr(self, key)))
        if self.state not in STATES:
            raise ValueError(f"No rules are recorded for the State {self.state!r}")
        if self.overtime_days_per_month <= 0 or self.overtime_hours_per_day <= 0:
            raise ValueError("Overtime days and hours must be above zero")


@dataclass(frozen=True)
class Period:
    year: int
    month: int

    @property
    def start(self) -> date:
        return date(self.year, self.month, 1)

    @property
    def end(self) -> date:
        return date(self.year, self.month, self.days)

    @property
    def days(self) -> int:
        return monthrange(self.year, self.month)[1]


@dataclass(frozen=True)
class Line:
    """One amount, and everything needed to explain it."""

    code: str
    label: str
    amount: Decimal
    why: str
    base: Decimal | None = None
    rate: Decimal | None = None
    rule_ids: tuple[str, ...] = ()


@dataclass(frozen=True)
class PayWarning:
    code: str
    message: str
    blocking: bool = False  # must be fixed before statutory files are generated


@dataclass(frozen=True)
class Payslip:
    employee: Employee
    month: MonthInput
    paid_days: Decimal
    earnings: tuple[Line, ...]
    deductions: tuple[Line, ...]
    employer: tuple[Line, ...]
    statutory_wages: Line
    epf_wages: Decimal
    eps_wages: Decimal
    edli_wages: Decimal
    esic_wages: Decimal
    esic_covered: bool
    warnings: tuple[PayWarning, ...]
    settled: bool = False  # includes a final settlement
    tax_free: Decimal = ZERO  # the part of a final settlement that is not taxed

    @property
    def gross(self) -> Decimal:
        return sum((line.amount for line in self.earnings), ZERO)

    @property
    def total_deductions(self) -> Decimal:
        return sum((line.amount for line in self.deductions), ZERO)

    @property
    def net(self) -> Decimal:
        return self.gross - self.total_deductions


@dataclass(frozen=True)
class EsicLeaver:
    """Someone not paid this month who must still be reported to ESIC once."""

    name: str
    esic_number: str = field(repr=False)
    reason: int
    last_day: date


@dataclass(frozen=True)
class PayrollRun:
    firm: Firm
    period: Period
    payslips: tuple[Payslip, ...]
    firm_charges: tuple[Line, ...] = ()  # calculated on the firm's totals, not per person
    warnings: tuple[PayWarning, ...] = ()
    esic_leavers: tuple[EsicLeaver, ...] = ()
