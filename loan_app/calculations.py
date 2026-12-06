"""Fixed-payment reducing-balance classroom model; amounts rounded half up."""
from calendar import monthrange
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from .clock import today

CENT = Decimal('0.01')
MAX_PRINCIPAL = Decimal('100000000')


class ValidationError(ValueError):
    """An actionable error caused by invalid domain input."""


def decimal_number(value, label='Value'):
    try:
        if isinstance(value, bool):
            raise ValueError()
        text = str(value)
        if len(text) > 80:
            raise ValueError()
        result = Decimal(text)
        if not result.is_finite():
            raise ValueError()
        return result
    except (InvalidOperation, TypeError, ValueError) as exc:
        raise ValidationError(f'{label} must be a finite number.') from exc


def money(value):
    result = decimal_number(value)
    if abs(result) > MAX_PRINCIPAL * 1000:
        raise ValidationError('Amount exceeds the supported limit.')
    return result.quantize(CENT, rounding=ROUND_HALF_UP)


def validate_terms(principal, annual_rate_percent, months):
    p = decimal_number(principal, 'Principal')
    annual = decimal_number(annual_rate_percent, 'Annual rate')
    term = decimal_number(months, 'Term')
    if not Decimal('1') <= p <= MAX_PRINCIPAL or p != money(p):
        raise ValidationError('Principal must be PHP 1 to 100,000,000 with at most two decimals.')
    if not 0 <= annual <= 100:
        raise ValidationError('Annual rate must be between 0 and 100 percent.')
    if annual != annual.quantize(Decimal('0.0001')):
        raise ValidationError('Annual rate supports at most four decimal places.')
    if not 1 <= term <= 360 or term != int(term):
        raise ValidationError('Term must be a whole number from 1 to 360 months.')
    return p, annual / Decimal('1200'), int(term)


def monthly_payment(principal, annual_rate_percent, months):
    principal, monthly_rate, months = validate_terms(principal, annual_rate_percent, months)
    if monthly_rate == 0:
        installment = principal / months
    else:
        installment = principal * monthly_rate / (1 - (1 + monthly_rate) ** (-months))
    return money(installment)


def add_months(dt, months):
    idx = dt.month - 1 + months
    year, month = dt.year + idx // 12, idx % 12 + 1
    return date(year, month, min(dt.day, monthrange(year, month)[1])).isoformat()


def amortization_schedule(principal, annual_rate_percent, months, start_date=None):
    p, rate, n = validate_terms(principal, annual_rate_percent, months)
    payment = monthly_payment(p, annual_rate_percent, n)
    balance = money(p)
    rows = []
    try:
        if isinstance(start_date, str):
            start = date.fromisoformat(start_date)
            if start.isoformat() != start_date:
                raise ValueError()
        else:
            start = start_date if start_date is not None else today()
        if not isinstance(start, date) or start.year > 9900:
            raise ValueError()
    except (TypeError, ValueError) as exc:
        raise ValidationError('Start date must be YYYY-MM-DD before year 9901.') from exc
    for month in range(1, n + 1):
        interest = money(balance * rate)
        installment = min(payment, money(balance + interest))
        if month == n:
            installment = money(balance + interest)
        principal_paid = money(installment - interest)
        balance = money(balance - principal_paid)
        rows.append(dict(installment=month, due_date=add_months(start, month),
                         payment=float(installment), principal=float(principal_paid),
                         interest=float(interest), balance=float(max(balance, Decimal('0')))))
    return rows


@dataclass
class Loan:
    member_id: int
    principal: Decimal
    annual_rate: Decimal
    term_months: int
    status: str = 'active'

    def payment(self):
        return monthly_payment(self.principal, self.annual_rate, self.term_months)

    def schedule(self, start=None):
        return amortization_schedule(self.principal, self.annual_rate, self.term_months, start)


class Ledger:
    """Encapsulate the contractual total; distinguish it from principal balance."""
    def __init__(self, schedule, payments):
        self._schedule = schedule
        self.__total = money(sum((money(r['payment']) for r in schedule), Decimal('0')))
        self.paid = money(sum((money(p['amount']) for p in payments), Decimal('0')))

    @property
    def total(self):
        return self.__total

    @property
    def balance(self):
        return max(Decimal('0.00'), money(self.__total - self.paid))

    def next_payment(self):
        """Unpaid portion of the earliest unpaid installment."""
        allocated = self.paid
        for row in self._schedule:
            installment = money(row['payment'])
            if allocated >= installment:
                allocated -= installment
                continue
            return min(money(installment - allocated), self.balance)
        return Decimal('0.00')
