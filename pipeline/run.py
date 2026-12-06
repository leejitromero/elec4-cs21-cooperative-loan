"""CLI and web pipeline orchestrator with durable per-stage logs."""
import json
from time import perf_counter
from pathlib import Path

from loan_app.calculations import ValidationError
from loan_app.db import connect
from .base import PipelineError
from .acquire import AcquireStage
from .validate import ValidateStage
from .clean import CleanStage
from .process import ProcessStage
from .store import StoreStage
from .serve import ServeStage


def execute_pipeline(content, source='CSV upload'):
    result = {'status': 'done', 'source': source, 'stages': [], 'errors': [], 'summary': {}}
    records = content
    for stage in (AcquireStage(), ValidateStage(), CleanStage(), ProcessStage(), StoreStage(), ServeStage()):
        started = perf_counter()
        count_in = len(records) if isinstance(records, list) else 1
        log = {'stage': stage.name, 'records_in': count_in, 'status': 'done'}
        try:
            records = stage.run(records)
            if isinstance(stage, ValidateStage):
                result['errors'] = records['errors']
                records = records['records']
            if isinstance(stage, ServeStage):
                result['summary'] = records
                count_out = records['valid_records']
            else:
                count_out = len(records)
            log['records_out'] = count_out
            log['notes'] = stage._notes
        except (PipelineError, ValidationError) as exc:
            log.update(status='failed', records_out=0, error=str(exc))
            result['status'] = 'failed'
            result['errors'].append({'stage': stage.name, 'error': str(exc)})
        finally:
            log['duration_ms'] = round((perf_counter()-started)*1000, 3)
            result['stages'].append(log)
        if log['status'] == 'failed':
            break
    with connect() as db:
        cursor = db.execute('INSERT INTO pipeline_runs(source,result_json) VALUES(?,?)',
                            (source, json.dumps(result)))
        result['id'] = cursor.lastrowid
    return result


def main():
    import argparse
    from app import create_app
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('csv', nargs='?', default='data/raw/loans.csv')
    args = parser.parse_args()
    app = create_app()
    with app.app_context():
        result = execute_pipeline(Path(args.csv).read_text(encoding='utf-8-sig'), source=Path(args.csv).name)
        target = Path('data/processed/last-run.json')
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(result, indent=2), encoding='utf-8')
        print(json.dumps(result, indent=2))
        if result['status'] == 'failed':
            raise SystemExit(1)


if __name__ == '__main__':
    main()
