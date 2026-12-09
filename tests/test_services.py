from datetime import date
from decimal import Decimal
from pathlib import Path
from unittest.mock import Mock, patch
import requests

from loan_app.calculations import ValidationError
from loan_app.db import connect
from loan_app.services import HolidayService, HolidayServiceError, PaymentService, PaymentServiceError
from tests.support import AppCase


class IntegrationTests(AppCase):
    def configure_payment(self):
        self.app.config.update(XENDIT_SECRET_KEY='xnd_development_unittest', XENDIT_CALLBACK_TOKEN='test-callback-token')

    @patch('loan_app.services.requests.get')
    def test_holidays_success_cache_and_adjustment(self, get):
        get.return_value.json.return_value = [{'date':'2026-12-25','name':'Christmas Day','nationalHoliday':True,'holidayTypes':['Public']}]
        with self.app.app_context():
            service=HolidayService()
            self.assertEqual(service.get_ph_holidays(2026)[0]['name'], 'Christmas Day')
            service.get_ph_holidays(2026)
            self.assertEqual(get.call_count, 1)
            rows=service.annotate_schedule([{'due_date':'2026-12-25'}])
            self.assertEqual(rows[0]['suggested_date'], '2026-12-28')
            self.assertEqual(rows[0]['due_date'], '2026-12-25')

    @patch('loan_app.services.requests.get')
    def test_holidays_timeout_rate_limit_and_bad_payload(self, get):
        self.app.config['HOLIDAY_FALLBACK'] = False
        with self.app.app_context():
            for failure in [requests.Timeout('timeout'), requests.HTTPError('429')]:
                get.side_effect=failure
                with self.assertRaises(HolidayServiceError):HolidayService().get_ph_holidays(2026)
            get.side_effect=None
            get.return_value.json.return_value={'wrong':'shape'}
            with self.assertRaises(HolidayServiceError):HolidayService().get_ph_holidays(2026)
            with self.assertRaises(ValidationError):HolidayService().get_ph_holidays(1990)
        self.login()
        self.assertEqual(self.client.get('/api/holidays/2026').status_code,503)

    def test_payment_configuration_and_live_key_rejected(self):
        with self.app.app_context():
            with self.assertRaises(PaymentServiceError):PaymentService()
            self.app.config['XENDIT_SECRET_KEY']='xnd_production_not_allowed'
            with self.assertRaises(PaymentServiceError):PaymentService()
            with self.assertRaises(PaymentServiceError):PaymentService.validate_url('https://example.com/checkout')

    @patch('loan_app.services.requests.post')
    def test_checkout_database_amount_and_reuse(self, post):
        self.configure_payment();self.login('member')
        post.return_value.json.return_value={'payment_session_id':'ps-unit-1','payment_link_url':'https://checkout-staging.xendit.co/sessions/ps-unit-1'}
        expected=self.client.get('/api/loans/1').json['next_payment']
        result=self.mutate('/api/loans/1/checkout', {'amount':0.01})
        self.assertEqual(result.status_code,201)
        self.assertEqual(result.json['amount'],expected)
        self.assertEqual(post.call_args.kwargs['json']['amount'],expected)
        self.assertEqual(self.mutate('/api/loans/1/checkout').status_code,200)
        self.assertEqual(post.call_count,1)
        self.assertEqual(self.mutate('/api/loans/2/checkout').status_code,403)

    @patch('loan_app.services.requests.post', side_effect=requests.Timeout())
    def test_checkout_failure_no_ledger_write(self, post):
        self.configure_payment();self.login()
        before=self.client.get('/api/loans/1').json['paid']
        self.assertEqual(self.mutate('/api/loans/1/checkout').status_code,503)
        self.assertEqual(self.client.get('/api/loans/1').json['paid'],before)

    def insert_pending(self):
        self.configure_payment()
        with self.app.app_context(), connect() as db:
            db.execute("INSERT INTO payment_requests(loan_id,provider_id,reference,amount,status,checkout_url) VALUES(1,'ps-unit-1','ORDER-TEST',100,'ACTIVE','https://dev.xen.to/test')")

    @patch('loan_app.services.requests.get')
    def test_webhook_verified_success_and_duplicate(self,get):
        self.insert_pending();self.login()
        before=self.client.get('/api/loans/1').json['paid']
        event={'event':'payment_session.completed','data':{'payment_session_id':'ps-unit-1','status':'COMPLETED'}}
        get.return_value.json.return_value={'payment_session_id':'ps-unit-1','reference_id':'ORDER-TEST','amount':100,'currency':'PHP','country':'PH','status':'COMPLETED'}
        self.assertEqual(self.client.post('/xendit/webhook',json=event).status_code,401)
        for _ in range(2):
            result=self.client.post('/xendit/webhook',json=event,headers={'x-callback-token':'test-callback-token'})
            self.assertEqual(result.status_code,200)
        self.assertEqual(self.client.get('/api/loans/1').json['paid'],before+100)
        self.assertEqual(get.call_count,2)

    @patch('loan_app.services.requests.get')
    def test_expired_canceled_unconfirmed_and_mismatch(self,get):
        self.insert_pending();self.login()
        before=self.client.get('/api/loans/1').json['paid']
        for status,event_name in [('ACTIVE','completed'),('EXPIRED','expired'),('CANCELED','canceled')]:
            get.return_value.json.return_value={'payment_session_id':'ps-unit-1','reference_id':'ORDER-TEST','amount':100,'currency':'PHP','country':'PH','status':status}
            result=self.client.post('/xendit/webhook',json={'event':f'payment_session.{event_name}','data':{'payment_session_id':'ps-unit-1'}},headers={'x-callback-token':'test-callback-token'})
            self.assertEqual(result.status_code,200)
            self.assertEqual(self.client.get('/api/loans/1').json['paid'],before)
        get.return_value.json.return_value={'payment_session_id':'ps-unit-1','reference_id':'ORDER-TEST','amount':999,'currency':'PHP','country':'PH','status':'COMPLETED'}
        with self.app.app_context(), self.assertRaises(PaymentServiceError):PaymentService().verify_session('ps-unit-1','ORDER-TEST',Decimal('100'))

    @patch('loan_app.services.requests.get',side_effect=requests.Timeout())
    def test_payment_verification_timeout_retriable(self,get):
        self.insert_pending()
        event={'event':'payment_session.completed','data':{'payment_session_id':'ps-unit-1'}}
        result=self.client.post('/xendit/webhook',json=event,headers={'x-callback-token':'test-callback-token'})
        self.assertEqual(result.status_code,503)
        self.assertIn('error',result.json)


    @patch('loan_app.services.requests.get')
    def test_dashboard_id_requires_verified_completion_and_is_idempotent(self, get):
        self.insert_pending();self.login()
        before=self.client.get('/api/loans/1').json['paid']
        event={'event':'payment_session.completed','data':{'id':'ps-unit-1','status':'COMPLETED'}}
        verified={'payment_session_id':'ps-unit-1','reference_id':'ORDER-TEST','amount':100,
                  'currency':'PHP','country':'PH','status':'ACTIVE'}
        get.return_value.json.return_value=verified
        headers={'x-callback-token':'test-callback-token'}
        self.assertEqual(self.client.post('/xendit/webhook',json=event,headers=headers).json['status'],'ACTIVE')
        self.assertEqual(self.client.get('/api/loans/1').json['paid'],before)
        get.return_value.json.return_value=dict(verified,status='COMPLETED')
        for _ in range(2):
            self.assertEqual(self.client.post('/xendit/webhook',json=event,headers=headers).json['status'],'COMPLETED')
        self.assertEqual(self.client.get('/api/loans/1').json['paid'],before+100)

    @patch('loan_app.services.requests.get')
    def test_unregistered_dashboard_probe_is_acknowledged_without_credit(self, get):
        self.configure_payment()
        with self.app.app_context(),connect() as db:
            before={table:db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0]
                    for table in ('payments','payment_requests')}
        for field in ('id','payment_session_id'):
            event={'event':'payment_session.completed','data':{field:'ps-unregistered-dashboard-probe','status':'COMPLETED'}}
            self.assertEqual(self.client.post('/xendit/webhook',json=event).status_code,401)
            result=self.client.post('/xendit/webhook',json=event,headers={'x-callback-token':'test-callback-token'})
            self.assertEqual(result.status_code,200)
            self.assertEqual(result.json,{'ok':True,'ignored':True,'reason':'unregistered_session'})
        get.assert_not_called()
        with self.app.app_context(),connect() as db:
            after={table:db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0] for table in before}
        self.assertEqual(before,after)

    @patch('loan_app.services.requests.get')
    def test_conflicting_or_invalid_webhook_identifiers_are_rejected(self, get):
        self.insert_pending()
        for data in ({'id':'ps-unit-1','payment_session_id':'ps-other'},
                     {'id':'ps-../../invalid'}, {}, {'id':['ps-unit-1']}):
            result=self.client.post('/xendit/webhook',json={'event':'payment_session.completed','data':data},
                                    headers={'x-callback-token':'test-callback-token'})
            self.assertEqual(result.status_code,400)
        get.assert_not_called()
        with self.app.app_context(),connect() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM payments WHERE reference='ps-unit-1'").fetchone()[0],0)


    @patch('loan_app.services.requests.post')
    def test_member_can_checkout_again_after_expiry_without_duplicate_customer(self, post):
        self.configure_payment();self.login('member')
        seen=set()
        def provider_response(*args, **kwargs):
            customer_ref=kwargs['json']['customer']['reference_id']
            if customer_ref in seen:
                raise requests.HTTPError('409 duplicate inline customer reference')
            seen.add(customer_ref)
            response=Mock()
            response.json.return_value={'payment_session_id':f'ps-cycle-{len(seen)}',
                                        'payment_link_url':f'https://checkout-staging.xendit.co/sessions/ps-cycle-{len(seen)}'}
            return response
        post.side_effect=provider_response
        first=self.mutate('/api/loans/1/checkout')
        self.assertEqual(first.status_code,201)
        self.assertEqual(self.mutate('/api/loans/1/checkout').status_code,200)
        self.assertEqual(post.call_count,1)
        with self.app.app_context(),connect() as db:
            db.execute("UPDATE payment_requests SET status='EXPIRED' WHERE id=?",(first.json['id'],))
        second=self.mutate('/api/loans/1/checkout')
        self.assertEqual(second.status_code,201)
        self.assertNotEqual(first.json['id'],second.json['id'])
        self.assertEqual(first.json['amount'],second.json['amount'])
        self.assertEqual(post.call_count,2)
