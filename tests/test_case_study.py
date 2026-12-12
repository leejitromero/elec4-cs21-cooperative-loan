"""CS-21 capital, applications, delinquency, and serverless storage regressions."""
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import MagicMock, patch
import sqlite3
import tempfile
import unittest
import uuid

import requests
import turso_serverless

from app import create_app
from loan_app.clock import today
from loan_app.calculations import Loan
from loan_app.db import connect, admin_credentials, BoundedTursoSession, DatabaseUnavailableError
from scripts.seed import seed_capital_and_applications
from loan_app.domain import delinquency
from tests.support import AppCase
from tests.test_api import NEW_MEMBER


class CaseStudyTests(AppCase):
    def new_member(self):
        self.login()
        response = self.mutate('/api/members', NEW_MEMBER)
        self.assertEqual(response.status_code, 201)
        return response.json['id']

    def application(self, member_id=1):
        return dict(member_id=member_id, principal=12000, annual_rate=9, term_months=12,
                    purpose='Case study request', start_date=today().isoformat())

    def test_share_capital_post_running_balance_and_separation(self):
        member_id = self.new_member()
        path = f'/api/members/{member_id}/shares'
        before = self.client.get('/api/dashboard').json['paid']
        entry = dict(amount=100, entry_type='contribution', posted_on=today().isoformat(), submission_id=str(uuid.uuid4()))
        self.assertEqual(self.mutate(path, entry).json['balance'], 100)
        self.assertEqual(self.mutate(path, dict(entry, submission_id=str(uuid.uuid4()), entry_type='withdrawal', amount=40)).json['balance'], 60)
        ledger = self.client.get(path).json
        self.assertEqual([row['running_balance'] for row in ledger['entries']], [100, 60])
        self.assertEqual(self.client.get('/api/dashboard').json['paid'], before)
        self.assertEqual(self.mutate(path, entry).status_code, 201)
        self.assertEqual(len(self.client.get(path).json['entries']), 2)
        self.assertEqual(self.mutate(f'/api/members/{member_id}', method='DELETE').status_code, 409)

    def test_share_validation_and_historical_overdraw(self):
        member_id = self.new_member()
        path = f'/api/members/{member_id}/shares'
        entry = dict(amount=100, entry_type='contribution', posted_on=today().isoformat())
        for amount in (0, -1, 'NaN', 'Infinity', '0.001', 100000001):
            with self.subTest(amount=amount):
                self.assertEqual(self.mutate(path, dict(entry, amount=amount)).status_code, 400)
        self.assertEqual(self.mutate(path, dict(entry, posted_on=(today()+timedelta(days=1)).isoformat())).status_code, 400)
        with self.app.app_context(), connect() as db:
            db.execute('UPDATE members SET joined=? WHERE id=?', ((today()-timedelta(days=30)).isoformat(), member_id))
        self.assertEqual(self.mutate(path, entry).status_code, 201)
        withdrawal = dict(entry, amount=20, entry_type='withdrawal', posted_on=(today()-timedelta(days=1)).isoformat())
        self.assertEqual(self.mutate(path, withdrawal).status_code, 409)
        self.assertEqual(self.client.get(path).json['balance'], 100)

    def test_member_share_permissions_and_new_pages(self):
        self.login('member')
        self.assertEqual(self.client.get('/api/members/1/shares').status_code, 200)
        self.assertEqual(self.client.get('/api/members/2/shares').status_code, 403)
        self.assertEqual(self.mutate('/api/members/1/shares').status_code, 403)
        self.assertEqual(self.client.get('/share-capital').status_code, 200)
        self.assertEqual(self.client.get('/share-capital?member_id=2').status_code, 403)
        self.assertEqual(self.client.get('/applications/new').status_code, 200)
        self.assertEqual(self.client.get('/api/reports/delinquent').status_code, 403)

    def test_member_application_approval_is_atomic_and_scoped(self):
        self.login('member')
        before = len(self.client.get('/api/loans').json['data'])
        response = self.mutate('/api/loan-applications', self.application())
        self.assertEqual(response.status_code, 201)
        application_id = response.json['id']
        self.assertEqual(len(self.client.get('/api/loans').json['data']), before)
        self.assertTrue(all(row['member_id'] == 1 for row in self.client.get('/api/loan-applications').json['data']))
        self.assertEqual(self.mutate('/api/loan-applications', self.application(2)).status_code, 403)
        review_path = f'/api/loan-applications/{application_id}/review'
        self.assertEqual(self.mutate(review_path, {'decision': 'approved'}).status_code, 403)
        self.login()
        response = self.mutate(review_path, dict(decision='approved', annual_rate=6, term_months=24))
        self.assertEqual(response.status_code, 200)
        loan_id = response.json['loan_id']
        loan = self.client.get(f'/api/loans/{loan_id}').json
        self.assertEqual((loan['annual_rate'], loan['term_months']), (6, 24))
        count = len(self.client.get('/api/loans').json['data'])
        self.assertEqual(self.mutate(review_path, {'decision': 'approved'}).status_code, 409)
        self.assertEqual(len(self.client.get('/api/loans').json['data']), count)
        self.login('member', email='member2@coop.demo')
        self.assertEqual(self.client.get(f'/api/loan-applications/{application_id}').status_code, 403)

    def test_rejection_requires_reason_and_creates_no_loan(self):
        self.login()
        response = self.mutate('/api/loan-applications', self.application())
        path = f'/api/loan-applications/{response.json["id"]}/review'
        count = len(self.client.get('/api/loans').json['data'])
        self.assertEqual(self.mutate(path, {'decision': 'rejected'}).status_code, 400)
        self.assertEqual(self.mutate(path, {'decision': 'rejected', 'decision_note': 'Missing fictional supporting details.'}).json['status'], 'rejected')
        self.assertEqual(len(self.client.get('/api/loans').json['data']), count)
        self.assertEqual(self.mutate(path, {'decision': 'approved'}).status_code, 409)

    def test_direct_officer_loan_keeps_application_history(self):
        member_id = self.new_member()
        response = self.mutate('/api/loans', self.application(member_id))
        self.assertEqual(response.status_code, 201)
        loan_id = response.json['id']
        row = self.client.get('/api/loan-applications').json['data'][0]
        self.assertEqual((row['status'], row['loan_id']), ('approved', loan_id))
        self.assertEqual(self.mutate(f'/api/loans/{loan_id}', method='DELETE').status_code, 204)
        self.assertIsNone(self.client.get(f'/api/loan-applications/{row["id"]}').json['loan_id'])
        self.assertEqual(self.mutate(f'/api/members/{member_id}', method='DELETE').status_code, 409)

    def test_case_study_fixture_upgrade_is_repeatable_without_refilling(self):
        with self.app.app_context(), connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM share_entries').fetchone()[0], 20)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM loan_applications').fetchone()[0], 20)
            db.execute('DELETE FROM share_entries WHERE member_id=20')
        with self.app.app_context():
            seed_capital_and_applications()
            with connect() as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM share_entries').fetchone()[0], 19)

    def test_delinquent_reporting_permissions_date_and_csv(self):
        self.assertEqual(self.client.get('/api/reports/delinquent').status_code, 401)
        self.login()
        result = self.client.get('/api/reports/delinquent?as_of=2026-12-05')
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json['summary']['loans'], 20)
        self.assertTrue(all(row['arrears'] > 0 for row in result.json['data']))
        self.assertIn('Delinquent loans report', self.client.get('/reports').text)
        csv = self.client.get('/reports.csv?view=delinquent&as_of=2026-12-05')
        self.assertIn('Arrears', csv.text)
        self.assertIn('coop-delinquent-loans.csv', csv.headers['Content-Disposition'])
        for bad in ('20261205', 'bad', (today()+timedelta(days=1)).isoformat()):
            self.assertEqual(self.client.get('/api/reports/delinquent?as_of='+bad).status_code, 400)
        self.assertEqual(self.client.get('/api/reports/delinquent?as_of=2026-10-01').json['data'], [])


class DelinquencyTests(unittest.TestCase):
    def test_partial_due_today_and_historical_payment_cutoff(self):
        loan = dict(schedule=Loan(1, 12000, 0, 12).schedule('2026-01-01'), total_repayable=12000,
                    payments=[{'amount':500,'paid_on':'2026-02-01'}, {'amount':2000,'paid_on':'2026-03-02'}])
        report = delinquency(loan, date(2026, 3, 1))
        self.assertEqual((report['arrears'], report['overdue_installments'], report['days_past_due']), (500, 1, 28))
        self.assertEqual(report['balance_as_of'], 11500)
        self.assertEqual(delinquency(loan, date(2026, 3, 2))['arrears'], 0)
        self.assertEqual(delinquency(loan, date(2026, 2, 1))['arrears'], 0)


class CleanWorkspaceTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.settings = dict(TESTING=True, DATABASE=Path(self.directory.name)/'clean.db',
                             SECRET_KEY='isolated-clean-workspace', APP_ENV='development',
                             ADMIN_EMAIL='admin@clean.local', ADMIN_PASSWORD='', LOAD_SAMPLES=False,
                             TURSO_DATABASE_URL='', TURSO_AUTH_TOKEN='')
        self.app = create_app(self.settings)

    def tearDown(self):
        self.directory.cleanup()

    def test_fresh_install_has_one_admin_and_no_operational_records(self):
        with self.app.app_context(), connect() as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM users').fetchone()[0], 1)
            self.assertEqual(db.execute("SELECT role FROM users").fetchone()[0], 'admin')
            for table in ('members','loans','payments','share_entries','loan_applications','payment_requests','pipeline_records','pipeline_runs'):
                self.assertEqual(db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0], 0, table)

    def test_manual_login_never_embeds_password_or_demo_accounts(self):
        with self.app.app_context():
            credentials = admin_credentials()
        client = self.app.test_client()
        page = client.get('/login')
        self.assertNotIn(credentials['password'], page.text)
        self.assertNotIn('data-password=', page.text)
        self.assertNotIn('Try the demo', page.text)
        with client.session_transaction() as session:
            token = session['csrf_token']
        response = client.post('/login', data=dict(email=credentials['email'], password=credentials['password'], csrf_token=token))
        self.assertEqual(response.status_code, 302)
        self.assertIn('Sign out</button>', client.get('/').text)

    def test_restart_keeps_the_same_account_and_does_not_add_samples(self):
        with self.app.app_context():
            first = admin_credentials()
        second = create_app(self.settings)
        with second.app_context(), connect() as db:
            self.assertEqual(admin_credentials(), first)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM users').fetchone()[0], 1)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM members').fetchone()[0], 0)

    def test_clean_readiness_does_not_claim_presentation_quota(self):
        from scripts.preflight import inspect
        self.assertEqual(inspect(self.app)['status'], 'PASS')
        presentation = inspect(self.app, presentation=True)
        self.assertEqual(presentation['status'], 'FAIL')
        self.assertTrue(any(row['status']=='FAIL' and 'sample accounts' in row['name'] for row in presentation['checks']))


class VercelStorageTests(unittest.TestCase):
    def test_vercel_requires_persistent_storage_and_does_not_seed_during_import(self):
        base = dict(TESTING=True, VERCEL_RUNTIME=True, INITIALIZE_DB=False, APP_ENV='production',
                    SECRET_KEY='unit-test-stable-secret-over-32-characters', SESSION_COOKIE_SECURE=True,
                    TURSO_DATABASE_URL='', TURSO_AUTH_TOKEN='')
        with self.assertRaisesRegex(RuntimeError, 'persistent Turso'):
            create_app(base)
        remote = dict(base, TURSO_DATABASE_URL='libsql://unit-test.turso.io', TURSO_AUTH_TOKEN='unit-token',
                      ADMIN_EMAIL='admin@unit.local', ADMIN_PASSWORD='unit-officer-password')
        with patch('app.init_db') as initialize:
            app = create_app(remote)
            initialize.assert_not_called()
        with app.app_context():
            self.assertEqual(admin_credentials()['password'], 'unit-officer-password')
        for key in ('TURSO_AUTH_TOKEN', 'ADMIN_PASSWORD'):
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                create_app(dict(remote, **{key:''}))

    @patch('loan_app.db.requests.post', side_effect=requests.Timeout())
    def test_remote_transport_timeout_has_no_automatic_write_retry(self, post):
        session = BoundedTursoSession('libsql://unit-test.turso.io', auth_token='unit-token')
        with self.assertRaises(DatabaseUnavailableError):
            session._post('/v3/pipeline', {'requests':[]})
        post.assert_called_once()
        self.assertEqual(post.call_args.kwargs['timeout'], 10)
        self.assertFalse(post.call_args.kwargs['allow_redirects'])

    def test_remote_connection_rolls_back_and_closes_on_integrity_error(self):
        with tempfile.TemporaryDirectory() as directory:
            app = create_app(dict(TESTING=True, LOAD_SAMPLES=False, SECRET_KEY='unit',
                                  DATABASE=Path(directory)/'local.db', APP_ENV='development'))
            app.config.update(TURSO_DATABASE_URL='libsql://unit-test.turso.io', TURSO_AUTH_TOKEN='unit-token')
            remote = MagicMock()
            with app.app_context(), patch('loan_app.db.turso_serverless.Connection', return_value=remote):
                with self.assertRaises(sqlite3.IntegrityError):
                    with connect():
                        raise turso_serverless.IntegrityError('duplicate')
            remote.rollback.assert_called_once()
            remote.close.assert_called_once()
