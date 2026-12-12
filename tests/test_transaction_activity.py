"""Financial effects, automatic references and safe browser retries."""
from decimal import Decimal
import uuid
from concurrent.futures import ThreadPoolExecutor

from loan_app.calculations import money
from loan_app.clock import today
from loan_app.db import connect
from loan_app.domain import account, loan_activity, portfolio
from tests.support import AppCase
from tests.test_api import NEW_LOAN


class TransactionActivityTests(AppCase):
    def new_loan(self, **changes):
        self.login()
        response = self.mutate('/api/loans', dict(NEW_LOAN, **changes))
        self.assertEqual(response.status_code, 201)
        return response.json

    def test_manual_references_are_server_generated_even_if_client_supplies_one(self):
        loan = self.new_loan()
        path = f'/api/loans/{loan["id"]}/payments'
        references = []
        for _ in range(2):
            response = self.mutate(path, {'amount': 100, 'paid_on': '2026-12-01', 'reference': 'CLIENT-CANNOT-CHOOSE'})
            self.assertEqual(response.status_code, 201)
            references.append(response.json['reference'])
        self.assertNotEqual(*references)
        for reference in references:
            self.assertRegex(reference, r'^PAY-\d{8}-[A-F0-9]{16}$')

    def test_share_references_are_automatic_and_retries_do_not_duplicate_capital(self):
        self.login('bookkeeper')
        path = '/api/members/1/shares'
        data = {'entry_type': 'contribution', 'amount': 25, 'posted_on': today().isoformat(),
                'submission_id': str(uuid.uuid4()), 'reference': 'UNTRUSTED-REFERENCE'}
        before = self.client.get(path).json
        first = self.mutate(path, data)
        replay = self.mutate(path, data)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.json, replay.json)
        after = self.client.get(path).json
        self.assertEqual(len(after['entries']), len(before['entries']) + 1)
        self.assertEqual(money(after['balance']) - money(before['balance']), Decimal('25.00'))
        reference = next(e['reference'] for e in after['entries'] if e['reference'] not in {e['reference'] for e in before['entries']})
        self.assertRegex(reference, r'^SH-\d{8}-[A-F0-9]{16}$')

    def test_changed_payload_or_loan_cannot_reuse_a_successful_submission(self):
        loan = self.new_loan()
        other = self.mutate('/api/loans', NEW_LOAN).json
        payload = {'amount': 100, 'paid_on': '2026-12-01', 'submission_id': str(uuid.uuid4())}
        path = f'/api/loans/{loan["id"]}/payments'
        self.assertEqual(self.mutate(path, payload).status_code, 201)
        self.assertEqual(self.mutate(path, dict(payload, amount=200)).status_code, 409)
        self.assertEqual(self.mutate(f'/api/loans/{other["id"]}/payments', payload).status_code, 409)
        self.assertEqual(self.client.get(f'/api/loans/{loan["id"]}').json['balance'], 11900)
        self.assertEqual(self.client.get(f'/api/loans/{other["id"]}').json['balance'], 12000)

    def test_submission_is_actor_bound_and_cannot_cross_posting_types(self):
        loan = self.new_loan()
        payload = {'amount': 100, 'paid_on': '2026-12-01', 'submission_id': str(uuid.uuid4())}
        path = f'/api/loans/{loan["id"]}/payments'
        self.assertEqual(self.mutate(path, payload).status_code, 201)
        self.login('bookkeeper')
        self.assertEqual(self.mutate(path, payload).status_code, 409)
        share = dict(payload, entry_type='contribution', posted_on='2026-12-01')
        self.assertEqual(self.mutate('/api/members/1/shares', share).status_code, 409)

    def test_invalid_submission_ids_and_failed_payments_leave_no_retry_record(self):
        loan = self.new_loan()
        path = f'/api/loans/{loan["id"]}/payments'
        for token in [None, '', 'not-a-uuid', 123, [], 'a'*500]:
            with self.subTest(token=token):
                self.assertEqual(self.mutate(path, {'amount': 10, 'paid_on': '2026-12-01', 'submission_id': token}).status_code, 400)
        token = str(uuid.uuid4())
        payload = {'amount': 12001, 'paid_on': '2026-12-01', 'submission_id': token}
        self.assertEqual(self.mutate(path, payload).status_code, 400)
        with self.app.app_context(), connect() as db:
            self.assertIsNone(db.execute('SELECT token FROM posting_submissions WHERE token=?', (token,)).fetchone())
        self.assertEqual(self.mutate(path, dict(payload, amount=100)).status_code, 201)

    def test_loan_plus_and_payment_minus_reconcile_with_existing_contract_balance(self):
        loan = self.new_loan(annual_rate=12)
        path = f'/api/loans/{loan["id"]}/payments'
        self.mutate(path, {'amount': 1000, 'paid_on': '2026-12-01'})
        data = self.client.get(f'/api/loans/{loan["id"]}').json
        first, payment = data['activity']
        self.assertEqual(first['sign'], '+')
        self.assertEqual(first['kind'], 'loan')
        self.assertEqual(first['amount'], data['total_repayable'])
        self.assertIn('scheduled interest', first['notes'])
        self.assertEqual(payment['sign'], '−')
        self.assertEqual(payment['kind'], 'payment')
        self.assertEqual(payment['amount'], 1000)
        self.assertEqual(payment['reference'], data['payments'][0]['reference'])
        self.assertEqual(payment['running_balance'], data['balance'])

    def test_backdated_and_same_day_payments_have_deterministic_running_balances(self):
        loan = self.new_loan()
        path = f'/api/loans/{loan["id"]}/payments'
        for amount, day in [(100, '2026-12-01'), (200, '2026-11-01'), (300, '2026-11-01')]:
            self.assertEqual(self.mutate(path, {'amount': amount, 'paid_on': day}).status_code, 201)
        data = self.client.get(f'/api/loans/{loan["id"]}').json
        self.assertEqual([r['amount'] for r in data['activity']], [12000, 200, 300, 100])
        self.assertEqual([r['running_balance'] for r in data['activity']], [12000, 11800, 11500, 11400])

    def test_full_settlement_replay_does_not_overpay_or_change_the_reference(self):
        loan = self.new_loan()
        payload = {'amount': 12000, 'paid_on': '2026-12-01', 'submission_id': str(uuid.uuid4())}
        path = f'/api/loans/{loan["id"]}/payments'
        first = self.mutate(path, payload)
        self.assertEqual(first.status_code, 201)
        self.assertEqual(self.mutate(path, payload).json, first.json)
        data = self.client.get(f'/api/loans/{loan["id"]}').json
        self.assertEqual(data['status'], 'paid')
        self.assertEqual(data['activity'][-1]['running_balance'], 0)
        self.assertEqual(len(data['payments']), 1)

    def test_simultaneous_retry_posts_one_payment_and_returns_the_same_receipt(self):
        loan = self.new_loan()
        payload = {'amount': 12000, 'paid_on': '2026-12-01', 'submission_id': str(uuid.uuid4())}
        path = f'/api/loans/{loan["id"]}/payments'
        cookie = self.client.get_cookie('session').value
        with self.client.session_transaction() as session:
            csrf = session['csrf_token']

        def send(_):
            with self.app.test_client() as client:
                client.set_cookie('session', cookie)
                return client.post(path, json=payload, headers={'X-CSRF-Token': csrf})

        with ThreadPoolExecutor(max_workers=2) as pool:
            responses = list(pool.map(send, range(2)))
        self.assertEqual([r.status_code for r in responses], [201, 201])
        self.assertEqual(responses[0].json, responses[1].json)
        self.assertEqual(len(self.client.get(f'/api/loans/{loan["id"]}').json['payments']), 1)

    def test_member_ui_is_scoped_and_shows_signed_amounts_without_reference_inputs(self):
        loan = self.new_loan()
        self.mutate(f'/api/loans/{loan["id"]}/payments', {'amount': 100, 'paid_on': '2026-12-01'})
        admin_page = self.client.get(f'/loan/{loan["id"]}').text
        self.assertNotIn('name="reference"', admin_page)
        self.assertIn('Automatic reference', admin_page)
        self.assertIn('data-post-once', admin_page)
        self.assertNotIn('name="reference"', self.client.get('/share-capital?member_id=1').text)
        self.login('member')
        page = self.client.get('/loans').text
        self.assertIn('data-movement="loan"', page)
        self.assertIn('data-movement="payment"', page)
        self.assertIn('+ Loan', page)
        self.assertIn('− Payment', page)
        self.assertNotIn('M-0002', page)
        self.assertEqual(self.client.get('/api/loans/2').status_code, 403)

    def test_portfolio_running_total_matches_account_totals_and_excludes_share_capital(self):
        with self.app.app_context(), connect() as db:
            rows = portfolio(db)
            events = loan_activity(rows)
            self.assertEqual(money(events[-1]['running_balance']), sum((money(r['balance']) for r in rows), Decimal('0')))
            self.assertTrue(all(e['kind'] in ('loan', 'payment') for e in events))
            member_rows = portfolio(db, 1)
            self.assertTrue(all(e['member_no'] == member_rows[0]['member_no'] for e in loan_activity(member_rows)))
        self.assertEqual(loan_activity([]), [])
