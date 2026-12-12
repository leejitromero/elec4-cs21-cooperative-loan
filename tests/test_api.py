from datetime import date
from loan_app.db import connect
from scripts.seed import seed_samples
from loan_app.domain import ConflictError, record_payment
from tests.support import AppCase

NEW_MEMBER = {'member_no':'M-TEST', 'name':'Fictional Test Member', 'email':'test@coop.demo',
              'phone':'', 'address':'', 'password':'generated-only-in-unit-tests'}
NEW_LOAN = {'member_id':1, 'principal':12000, 'annual_rate':0, 'term_months':12,
            'purpose':'Education', 'start_date':'2026-10-01'}


class ApiTests(AppCase):
    def test_anonymous_and_csrf(self):
        self.assertEqual(self.client.get('/api/loans').status_code, 401)
        self.assertEqual(self.client.post('/api/loans', json=NEW_LOAN).status_code, 400)
        self.assertEqual(self.client.get('/').status_code, 302)

    def test_login_wrong_password_and_member_scope(self):
        response = self.login(password='wrong-password')
        self.assertEqual(response.status_code, 200)
        self.assertIn('incorrect', response.text)
        self.login('member')
        self.assertTrue(all(r['member_id']==1 for r in self.client.get('/api/loans').json['data']))
        self.assertEqual(self.client.get('/api/loans/2').status_code, 403)
        self.assertEqual(self.client.get('/api/members').status_code, 403)
        self.assertEqual(self.mutate('/api/loans', NEW_LOAN).status_code, 403)
        self.assertEqual(self.mutate('/api/loans/1/payments').status_code, 403)

    def test_complete_member_crud_and_immediate_login(self):
        self.login()
        created = self.mutate('/api/members', dict(NEW_MEMBER, phone='09123456789'))
        self.assertEqual(created.status_code, 201)
        member_id = created.json['id']
        url = f'/api/members/{member_id}'
        self.assertEqual(self.client.get(url).json['phone'], '09123456789')
        for phone in ('0912345678', '091234567890', '0912345678a'):
            with self.subTest(phone=phone):
                self.assertEqual(self.mutate(url, dict(NEW_MEMBER, phone=phone), 'PUT').status_code, 400)
                self.assertEqual(self.client.get(url).json['phone'], '09123456789')
        changed = dict(NEW_MEMBER, name='Updated Fictional Member')
        self.assertEqual(self.mutate(f'/api/members/{member_id}', changed, 'PUT').status_code, 200)
        self.assertEqual(self.client.get(f'/api/members/{member_id}').json['name'], changed['name'])
        self.assertEqual(self.client.get(url).json['phone'], '')
        self.mutate('/logout')
        self.assertEqual(self.login('member', NEW_MEMBER['email'], NEW_MEMBER['password']).status_code, 302)
        self.assertEqual(self.client.get('/api/loans').json['data'], [])
        self.mutate('/logout');self.login()
        self.assertEqual(self.mutate(f'/api/members/{member_id}', method='DELETE').status_code, 204)
        self.assertEqual(self.client.get(f'/api/members/{member_id}').status_code, 404)

    def test_duplicates_invalid_member_and_not_found(self):
        self.login()
        self.assertEqual(self.mutate('/api/members', dict(NEW_MEMBER,email='member1@coop.demo')).status_code, 409)
        self.assertEqual(self.mutate('/api/members', dict(NEW_MEMBER,email='bad')).status_code, 400)
        for phone in ('0912345678', '091234567890', '0912345678a', '09123 56789', '０９１２３４５６７８９', 9123456789):
            with self.subTest(phone=phone):
                self.assertEqual(self.mutate('/api/members', dict(NEW_MEMBER,phone=phone)).status_code, 400)
        self.assertFalse(any(row['member_no']==NEW_MEMBER['member_no'] for row in self.client.get('/api/members').json['data']))
        self.assertEqual(self.client.get('/api/loans/99999').status_code, 404)
        self.assertEqual(self.mutate('/api/members/1', method='DELETE').status_code, 409)

    def test_loan_create_edit_delete(self):
        self.login()
        created = self.mutate('/api/loans', NEW_LOAN)
        self.assertEqual(created.status_code, 201)
        loan_id = created.json['id']
        self.assertEqual(created.json['balance'], 12000)
        updated = self.mutate(f'/api/loans/{loan_id}', dict(NEW_LOAN, principal=24000), 'PUT')
        self.assertEqual(updated.json['monthly_payment'], 2000)
        self.assertEqual(self.mutate(f'/api/loans/{loan_id}', method='DELETE').status_code, 204)
        self.assertEqual(self.client.get(f'/api/loans/{loan_id}').status_code, 404)

    def test_server_loan_validation(self):
        self.login()
        for fields in [dict(NEW_LOAN,member_id=999),dict(NEW_LOAN,member_id=1.5),dict(NEW_LOAN,principal='NaN'),
                       dict(NEW_LOAN,term_months=1.1),dict(NEW_LOAN,start_date='bad'),dict(NEW_LOAN,purpose='')]:
            with self.subTest(fields=fields):
                result = self.mutate('/api/loans', fields)
                self.assertEqual(result.status_code, 400)
                self.assertIn('error', result.json)
        result = self.mutate('/api/loans', dict(NEW_LOAN, term_months='12.0'))
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.json['term_months'], 12)

    def test_payment_validation_idempotent_retry_full_settlement(self):
        self.login()
        loan = self.mutate('/api/loans', NEW_LOAN).json
        url = f'/api/loans/{loan["id"]}/payments'
        values = {'amount':1000, 'paid_on':date.today().isoformat(),'submission_id':'b81c5d11-25d2-4ca9-9c5b-ec772d3d9455','notes':'Unit test'}
        for amount in ['bad', 'NaN', -1, 12001, '0.001']:
            self.assertEqual(self.mutate(url, dict(values,amount=amount)).status_code, 400)
        self.assertEqual(self.mutate(url, dict(values,paid_on='2026-02-30')).status_code, 400)
        first = self.mutate(url, values)
        replay = self.mutate(url, values)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(replay.status_code, 201)
        self.assertEqual(first.json, replay.json)
        self.assertRegex(first.json['reference'], r'^PAY-\d{8}-[A-F0-9]{16}$')
        self.assertEqual(self.mutate(url, dict(values,amount=11000,submission_id='f372ec4b-5f04-48fb-b64c-72df6cbdb9de')).status_code, 201)
        loan = self.client.get(f'/api/loans/{loan["id"]}').json
        self.assertEqual(loan['balance'], 0)
        self.assertEqual(loan['status'], 'paid')
        self.assertEqual(self.mutate(f'/api/loans/{loan["id"]}', method='DELETE').status_code, 409)

    def test_json_contract_and_schedule(self):
        self.csrf()
        valid = self.mutate('/api/schedule', {'principal':10000,'annual_rate':12,'months':12})
        self.assertEqual(valid.status_code, 200)
        self.assertEqual(valid.json['monthly_payment'], 888.49)
        self.assertEqual(self.mutate('/api/schedule', []).status_code, 400)
        self.assertEqual(self.mutate('/api/schedule').status_code, 400)

    def test_dashboard_reports_csv_and_pages(self):
        self.login()
        totals = self.client.get('/api/dashboard').json
        loans = self.client.get('/api/loans').json['data']
        self.assertAlmostEqual(totals['balance'], sum(r['balance'] for r in loans), places=2)
        self.assertEqual(len(totals['projections']), 6)
        for route in ['/', '/members', '/members/new', '/loans', '/loans/new', '/loan/1', '/reports', '/pipeline', '/compare', '/architecture']:
            with self.subTest(route=route), self.client.get(route) as response:self.assertEqual(response.status_code, 200)
        self.assertIn('Contract balance', self.client.get('/reports.csv').text)
        with self.client.get('/static/style.css') as response:self.assertEqual(response.status_code, 200)

    def test_pipeline_endpoints(self):
        self.login()
        response = self.mutate('/api/pipeline-runs')
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json['summary']['valid_records'], 20)
        self.assertEqual(self.client.get('/api/pipeline-runs').json['data']['id'], response.json['id'])
        self.assertEqual(len(self.client.get('/api/pipeline-records').json['data']), 20)
        self.assertEqual(self.mutate('/api/pipeline-runs', {'csv':'broken'}).status_code, 400)

    def test_seed_counts_idempotent_and_hashed(self):
        with self.app.app_context():
            seed_samples()
            with connect() as db:
                for role in ('admin','bookkeeper','loan_officer','member'):
                    self.assertEqual(db.execute('SELECT COUNT(*) FROM users WHERE role=?',(role,)).fetchone()[0],20)
                for table in ('members','loans','payments','payment_requests','pipeline_records','pipeline_runs'):
                    self.assertGreaterEqual(db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0],20)
                self.assertTrue(db.execute('SELECT password_hash FROM users LIMIT 1').fetchone()[0].startswith('scrypt:'))

    def test_custom_conflict_and_transaction_rollback(self):
        with self.app.app_context():
            with self.assertRaises(ConflictError):
                with connect() as db:
                    db.execute("INSERT INTO payment_requests(loan_id,provider_id,reference,amount,status) VALUES(1,'ps-test','pending',10,'ACTIVE')")
                    record_payment(db,1,{'amount':1,'paid_on':date.today().isoformat(),'reference':'blocked'})
            with connect() as db:self.assertIsNone(db.execute("SELECT 1 FROM payment_requests WHERE provider_id='ps-test'").fetchone())
