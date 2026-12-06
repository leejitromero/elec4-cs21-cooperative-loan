from datetime import date
from decimal import Decimal
import unittest
from loan_app.calculations import Loan, Ledger, ValidationError, add_months, monthly_payment, amortization_schedule, money


class CalculationTests(unittest.TestCase):
    def test_month_end_leap_year(self):
        self.assertEqual(add_months(date(2028, 1, 31), 1), '2028-02-29')
        self.assertEqual(add_months(date(2026, 12, 31), 2), '2027-02-28')

    def test_input_boundaries(self):
        for values in [(1, 0, 1), (100000000, 100, 360), (1, 100, 360), (1, 0, 360)]:
            with self.subTest(values=values):
                rows = amortization_schedule(*values)
                self.assertEqual(rows[-1]['balance'], 0)
                self.assertTrue(all(row['payment'] >= 0 for row in rows))
        for values in [(True, 1, 1), (1, -1, 1), (1, 101, 1), (1, 0, 361), ('inf', 0, 12), (1.005, 0, 1)]:
            with self.subTest(values=values), self.assertRaises(ValidationError):monthly_payment(*values)

    def test_bad_start_date(self):
        with self.assertRaises(ValidationError):Loan(1, 1000, 8, 12).schedule('2026-02-30')

    def test_domain_methods_and_partial_installment(self):
        loan = Loan(1, 12000, 0, 12)
        self.assertEqual(loan.payment(), Decimal('1000'))
        ledger = Ledger(loan.schedule('2026-01-01'), [{'amount': 250}])
        self.assertEqual(ledger.total, Decimal('12000'))
        self.assertEqual(ledger.balance, Decimal('11750'))
        self.assertEqual(ledger.next_payment(), Decimal('750'))

    def test_paid_ledger(self):
        ledger = Ledger(Loan(1, 12000, 0, 12).schedule(), [{'amount': 12000}])
        self.assertEqual(ledger.next_payment(), 0)
        self.assertEqual(ledger.balance, 0)

    def test_half_up_rounding(self):
        self.assertEqual(money('1.005'), Decimal('1.01'))
