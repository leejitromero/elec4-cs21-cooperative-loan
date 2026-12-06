"""The exact same calculation tests run against both comparison versions."""
import importlib.util
import os
from decimal import Decimal
import unittest

if os.getenv('COMPARISON_BASELINE'):
    spec = importlib.util.spec_from_file_location('comparison_calculations', 'ai-slop/calculations.py')
    calculations = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(calculations)
else:
    from loan_app import calculations


class CalculationContract(unittest.TestCase):
    def test_zero_interest(self):
        self.assertEqual(float(calculations.monthly_payment(12000, 0, 12)), 1000)

    def test_interest_formula(self):
        self.assertAlmostEqual(float(calculations.monthly_payment(10000, 12, 12)), 888.49, places=2)

    def test_negative_principal(self):
        with self.assertRaises(ValueError):calculations.monthly_payment(-100, 8, 12)

    def test_zero_months(self):
        with self.assertRaises(ValueError):calculations.monthly_payment(100, 8, 0)

    def test_fractional_months(self):
        with self.assertRaises(ValueError):calculations.monthly_payment(100, 8, 1.5)

    def test_nonfinite(self):
        with self.assertRaises(ValueError):calculations.monthly_payment(float('nan'), 8, 12)

    def test_zero_final_balance(self):
        rows = calculations.amortization_schedule(5000, 6, 12, '2026-01-31')
        self.assertEqual(rows[-1]['balance'], 0)

    def test_reconciles_principal(self):
        rows = calculations.amortization_schedule(12000, 12, 12, '2026-01-01')
        self.assertEqual(sum(Decimal(str(row['principal'])) for row in rows), Decimal('12000'))
