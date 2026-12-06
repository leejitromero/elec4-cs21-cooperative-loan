from pipeline.acquire import AcquireStage
from pipeline.validate import ValidateStage
from pipeline.clean import CleanStage
from pipeline.process import ProcessStage
from pipeline.store import StoreStage
from pipeline.serve import ServeStage
from pipeline.base import PipelineStage, PipelineError, recursive_total
from pipeline.run import execute_pipeline
from loan_app.calculations import ValidationError
from loan_app.db import connect
from tests.support import AppCase

HEADER = 'source_id,principal,annual_rate,term_months\n'
VALID = {'source_id': 'T-1', 'principal': '12000', 'annual_rate': '0', 'term_months': '12'}


class PipelineStages(AppCase):
    def test_acquire_positive_negative_boundary(self):
        stage = AcquireStage()
        self.assertIsInstance(stage, PipelineStage)
        self.assertEqual(len(stage.run(HEADER + 'T-1,12000,0,12\n')), 1)
        self.assertEqual(stage.run(HEADER), [])
        for content in ['', 'id,amount\n1,2', [], HEADER + '1,2,3\n', HEADER + 'x,1,0,1\n'*2001]:
            with self.subTest(content=str(content)[:50]), self.assertRaises(PipelineError):stage.run(content)

    def test_validate_positive_negative_boundary(self):
        stage = ValidateStage()
        self.assertEqual(len(stage.run([VALID])['records']), 1)
        self.assertEqual(stage.run([])['records'], [])
        self.assertEqual(len(stage.run([dict(VALID, principal='NaN')])['errors']), 1)
        self.assertEqual(len(stage.run([dict(VALID, term_months='1.5')])['errors']), 1)
        with self.assertRaises(PipelineError):stage.run('not records')

    def test_clean_positive_negative_boundary(self):
        stage = CleanStage()
        self.assertEqual(stage.run([dict(VALID, source_id=' T-1 '), VALID]), [VALID])
        self.assertEqual(stage.run([]), [])
        self.assertTrue(stage._notes)
        with self.assertRaises(PipelineError):stage.run([{}])

    def test_process_positive_negative_boundary(self):
        stage = ProcessStage()
        self.assertEqual(stage.run([VALID])[0]['monthly_payment'], 1000)
        self.assertEqual(stage.run([]), [])
        with self.assertRaises(ValidationError):stage.run([dict(VALID, principal='-1')])

    def test_store_positive_negative_boundary(self):
        stage = StoreStage()
        records = ProcessStage().run([VALID])
        with self.app.app_context():
            self.assertEqual(stage.run(records), records)
            self.assertEqual(stage.run([]), [])
            stage.run(records)
            with connect() as db:self.assertEqual(db.execute("SELECT COUNT(*) FROM pipeline_records WHERE source_id='T-1'").fetchone()[0], 1)
            with self.assertRaises(PipelineError):stage.run([{}])

    def test_serve_positive_negative_boundary(self):
        stage = ServeStage()
        self.assertEqual(stage.run(ProcessStage().run([VALID]))['principal_total'], 12000)
        self.assertEqual(stage.run([])['valid_records'], 0)
        with self.assertRaises(PipelineError):stage.run([{}])

    def test_recursion_large_and_empty(self):
        self.assertEqual(recursive_total([]), 0)
        self.assertEqual(recursive_total(list(range(2000))), sum(range(2000)))

    def test_live_pipeline_and_durable_errors(self):
        with self.app.app_context():
            result = execute_pipeline(HEADER + 'T-1,12000,0,12\nT-1,12000,0,12\nBAD,-1,0,12\n')
            self.assertEqual(result['summary']['valid_records'], 1)
            self.assertEqual(len(result['errors']), 1)
            self.assertEqual(len(result['stages']), 6)
            self.assertEqual(result['stages'][2]['records_in'], 2)
            self.assertEqual(result['stages'][2]['records_out'], 1)
            with connect() as db:self.assertIsNotNone(db.execute('SELECT * FROM pipeline_runs WHERE id=?', (result['id'],)).fetchone())

    def test_failed_run_is_recorded(self):
        with self.app.app_context():
            result = execute_pipeline('broken')
            self.assertEqual(result['status'], 'failed')
            self.assertEqual(result['stages'][0]['status'], 'failed')
