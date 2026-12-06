import csv
import io
from .base import PipelineError, PipelineStage

REQUIRED_COLUMNS = {'source_id', 'principal', 'annual_rate', 'term_months'}


class AcquireStage(PipelineStage):
    def __init__(self):
        super().__init__('Acquire')

    def run(self, content):
        if not isinstance(content, str) or not content.strip():
            raise PipelineError('Upload a nonempty UTF-8 CSV file.')
        try:
            byte_count = len(content.encode('utf-8'))
        except UnicodeError as exc:
            raise PipelineError('CSV must contain valid UTF-8 text.') from exc
        if byte_count > 1_000_000:
            raise PipelineError('CSV must be at most 1 MB.')
        try:
            reader = csv.DictReader(io.StringIO(content.lstrip('\ufeff')), strict=True)
            columns = {str(k).strip().lower() for k in reader.fieldnames or []}
            if reader.fieldnames and len(columns) != len(reader.fieldnames):
                raise PipelineError('CSV column names must be unique after trimming and lowercasing.')
            if not REQUIRED_COLUMNS <= columns:
                raise PipelineError('CSV requires source_id, principal, annual_rate, term_months.')
            rows = []
            while True:
                record = next(reader, None)
                if record is None:
                    break
                if None in record or any(v is None for v in record.values()):
                    raise PipelineError('CSV row has a different number of fields than the header.')
                rows.append({str(k).strip().lower(): v for k, v in record.items()})
                if len(rows) > 2000:
                    raise PipelineError('CSV limit is 2,000 data rows.')
            return rows
        except csv.Error as exc:
            raise PipelineError('CSV formatting is invalid.') from exc
