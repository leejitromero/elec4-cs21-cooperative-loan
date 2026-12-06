from loan_app.calculations import ValidationError, validate_terms
from .base import PipelineStage


class ValidateStage(PipelineStage):
    def __init__(self):
        super().__init__('Validate')

    def run(self, records):
        self.require_list(records)
        valid, errors = [], []
        for line, row in enumerate(records, 2):
            try:
                if not isinstance(row.get('source_id'), str) or not row['source_id'].strip() or len(row['source_id']) > 80:
                    raise ValidationError('source_id is required (maximum 80 characters).')
                validate_terms(row.get('principal'), row.get('annual_rate'), row.get('term_months'))
            except ValidationError as exc:
                errors.append({'row': line, 'error': str(exc)})
                continue
            valid.append(row)
        return {'records': valid, 'errors': errors}
