from .base import PipelineStage, PipelineError, recursive_total


class ServeStage(PipelineStage):
    def __init__(self):
        super().__init__('Serve')

    def run(self, records):
        self.require_list(records)
        if any('total_repayable' not in r or 'principal' not in r for r in records):
            raise PipelineError('Serve requires processed records.')
        return {'valid_records': len(records),
                'principal_total': round(recursive_total([r['principal'] for r in records]), 2),
                'total_repayable': round(recursive_total([r['total_repayable'] for r in records]), 2)}
