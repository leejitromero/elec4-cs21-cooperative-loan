"""Explicit sample loading must preserve existing data and be safe to repeat."""
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from app import create_app
from loan_app.db import connect
from scripts.seed import MEMBER_NAMES, OFFICER_NAMES, seed_hosted_samples


class HostedSampleTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        path = Path(self.directory.name)
        self.app = create_app(dict(TESTING=True, DATABASE=path/'records.db',
                                   CREDENTIALS_FILE=path/'sample-credentials.txt',
                                   ADMIN_CREDENTIALS_FILE=path/'admin-credentials.txt',
                                   SECRET_KEY='unit-test-session', APP_ENV='development', LOAD_SAMPLES=False,
                                   TURSO_DATABASE_URL='', TURSO_AUTH_TOKEN=''))

    def tearDown(self):
        self.directory.cleanup()

    def test_preserves_existing_records_and_password_hashes_and_runs_once(self):
        with self.app.app_context(), connect() as db:
            owner = dict(db.execute("SELECT * FROM users WHERE role='admin'").fetchone())
            db.execute("INSERT INTO members(member_no,name,email,joined) VALUES('EXISTING','Existing Member','existing@unit.test','2026-01-01')")
            original = dict(db.execute("SELECT * FROM members WHERE member_no='EXISTING'").fetchone())
        with self.app.app_context():
            self.assertTrue(seed_hosted_samples())
            with connect() as db:
                self.assertEqual(dict(db.execute('SELECT * FROM users WHERE id=?', (owner['id'],)).fetchone()), owner)
                self.assertEqual(dict(db.execute('SELECT * FROM members WHERE id=?', (original['id'],)).fetchone()), original)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM users WHERE role='admin'").fetchone()[0], 21)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM users WHERE role='member'").fetchone()[0], 20)
                for role in ('bookkeeper', 'loan_officer'):
                    self.assertEqual(db.execute('SELECT COUNT(*) FROM users WHERE role=?', (role,)).fetchone()[0], 20)
                for i, name in enumerate(MEMBER_NAMES, 1):
                    profile = db.execute('SELECT id,name FROM members WHERE member_no=?', (f'SAMPLE-{i:04d}',)).fetchone()
                    login = db.execute('SELECT name,member_id FROM users WHERE email=?', (f'member{i:02d}@coop.example',)).fetchone()
                    self.assertEqual(profile['name'], name)
                    self.assertEqual((login['name'], login['member_id']), (name, profile['id']))
                    self.assertEqual(db.execute('SELECT name FROM users WHERE email=?', (f'officer{i:02d}@coop.example',)).fetchone()[0], OFFICER_NAMES[i-1])
                for table in ('loans', 'share_entries', 'payments', 'payment_requests', 'pipeline_records', 'pipeline_runs'):
                    self.assertEqual(db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0], 20, table)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM loan_applications WHERE status='pending'").fetchone()[0], 5)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM loan_applications WHERE status='rejected'").fetchone()[0], 2)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM payment_requests WHERE status='SIMULATED'").fetchone()[0], 20)
                self.assertFalse(db.execute('PRAGMA foreign_key_check').fetchall())
                db.execute("UPDATE payments SET notes='Retained correction note' WHERE reference='SAMPLE-PAY-0001'")
                before = {t:db.execute('SELECT COUNT(*) FROM '+t).fetchone()[0] for t in ('users','members','loans','payments','pipeline_runs')}
            self.assertFalse(seed_hosted_samples())
            with connect() as db:
                self.assertEqual({t:db.execute('SELECT COUNT(*) FROM '+t).fetchone()[0] for t in before}, before)
                self.assertEqual(db.execute("SELECT notes FROM payments WHERE reference='SAMPLE-PAY-0001'").fetchone()[0], 'Retained correction note')

    def test_identifier_collision_rolls_back_the_entire_business_batch(self):
        with self.app.app_context(), connect() as db:
            db.execute("INSERT INTO members(member_no,name,email) VALUES('SAMPLE-0001','Existing Record','kept@unit.test')")
        with self.app.app_context():
            with self.assertRaisesRegex(ValueError, 'reserved sample identifier'):
                seed_hosted_samples()
            with connect() as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM users').fetchone()[0], 1)
                self.assertEqual(db.execute('SELECT COUNT(*) FROM members').fetchone()[0], 1)
                self.assertEqual(db.execute('SELECT COUNT(*) FROM loans').fetchone()[0], 0)
                self.assertFalse(db.execute("SELECT 1 FROM app_migrations WHERE name='hosted-presentation-v1-records'").fetchone())

    def test_interrupted_pipeline_resumes_without_duplicating_business_records(self):
        with self.app.app_context():
            with patch('pipeline.run.execute_pipeline', side_effect=ValueError('Interrupted pipeline')):
                with self.assertRaisesRegex(ValueError, 'Interrupted pipeline'):
                    seed_hosted_samples()
            with connect() as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM loans').fetchone()[0], 20)
                self.assertFalse(db.execute("SELECT 1 FROM app_migrations WHERE name='hosted-presentation-v1'").fetchone())
            self.assertTrue(seed_hosted_samples())
            with connect() as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM loans').fetchone()[0], 20)
                self.assertEqual(db.execute('SELECT COUNT(*) FROM pipeline_runs').fetchone()[0], 20)


if __name__ == '__main__':
    unittest.main()
