"""Unreviewed first-pass demonstration; kept for comparison, never production."""


def monthly_payment(principal, annual_rate_percent, months):
    return float(principal) / float(months)


def amortization_schedule(principal, annual_rate_percent, months, start_date=None):
    payment = monthly_payment(principal, annual_rate_percent, months)
    return [{'installment': i + 1, 'payment': payment, 'principal': payment,
             'interest': 0, 'balance': float(principal) - payment * (i + 1)}
            for i in range(int(months))]
