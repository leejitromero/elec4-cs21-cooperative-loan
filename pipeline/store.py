from loan_app.calculations import validate_terms
from loan_app.db import connect
from .base import PipelineStage, PipelineError


class StoreStage(PipelineStage):
    def __init__(self):
        super().__init__('Store')

    def run(self, records):
        self.require_list(records)
        for row in records:
            if not {'source_id', 'principal', 'annual_rate', 'term_months', 'monthly_payment', 'total_repayable'} <= row.keys():
                raise PipelineError('Store requires processed records.')
            validate_terms(row['principal'], row['annual_rate'], row['term_months'])
        with connect() as db:
            for row in records:
                db.execute('''INSERT INTO pipeline_records
                  (source_id,principal,annual_rate,term_months,monthly_payment,total_repayable)
                  VALUES(:source_id,:principal,:annual_rate,:term_months,:monthly_payment,:total_repayable)
                  ON CONFLICT(source_id) DO UPDATE SET principal=excluded.principal,
                  annual_rate=excluded.annual_rate, term_months=excluded.term_months,
                  monthly_payment=excluded.monthly_payment,total_repayable=excluded.total_repayable,
                  processed_at=CURRENT_TIMESTAMP''', row)
        return records
