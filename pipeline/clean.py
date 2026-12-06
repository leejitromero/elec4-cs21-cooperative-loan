from .base import PipelineStage


class CleanStage(PipelineStage):
    def __init__(self):
        super().__init__('Clean')

    def run(self, records):
        self.require_list(records)
        seen, cleaned, duplicates = set(), [], 0
        for record in records:
            row = {k: v.strip() if isinstance(v, str) else v for k, v in record.items()}
            source_id = row.get('source_id')
            if not isinstance(source_id, str) or not source_id:
                from .base import PipelineError
                raise PipelineError('Clean requires a validated source_id.')
            if source_id in seen:
                duplicates += 1
                continue
            seen.add(source_id)
            cleaned.append(row)
        self._notes.append(f'{duplicates} duplicate IDs removed; first valid row wins.')
        return cleaned
