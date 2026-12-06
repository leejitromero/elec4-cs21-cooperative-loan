from loan_app.calculations import Loan, decimal_number
from .base import PipelineStage


class ProcessStage(PipelineStage):
    def __init__(self):
        super().__init__('Process')

    def run(self, records):
        self.require_list(records)
        processed = []
        for row in records:
            loan = Loan(0, row.get('principal'), row.get('annual_rate'), row.get('term_months'))
            schedule = loan.schedule('2026-01-01')
            processed.append(dict(source_id=row['source_id'], principal=float(row['principal']),
                                  annual_rate=float(row['annual_rate']), term_months=int(decimal_number(row['term_months'])),
                                  monthly_payment=float(loan.payment()),
                                  total_repayable=round(sum(s['payment'] for s in schedule), 2)))
        return processed
