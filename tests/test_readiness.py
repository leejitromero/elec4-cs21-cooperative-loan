"""Regression cases found while preparing the complete local deployment handoff."""
from datetime import date, datetime, timezone
from pathlib import Path
from unittest.mock import patch
import json
import os
import tempfile
import unittest
import requests

from app import create_app
from loan_app.calculations import ValidationError, amortization_schedule, monthly_payment
from loan_app.clock import today
from loan_app.domain import uncollected_schedule
from loan_app.db import connect
from loan_app.services import HolidayService, PaymentService, PaymentServiceError
from pipeline.acquire import AcquireStage
from pipeline.base import PipelineError
from tests.support import AppCase
from tests.test_api import NEW_LOAN, NEW_MEMBER


class ReadinessTests(AppCase):
    def test_projection_excludes_already_collected_installments(self):
        rows=amortization_schedule(10000,12,12,'2026-01-01')
        total=round(sum(row['payment'] for row in rows),2)
        projected=uncollected_schedule({'paid':total,'schedule':rows})
        self.assertTrue(all(row['payment']==0 for row in projected))

    def test_partial_projection_reconciles_to_contract_balance(self):
        rows=amortization_schedule(10000,12,12,'2026-01-01')
        projected=uncollected_schedule({'paid':50,'schedule':rows})
        self.assertEqual(projected[0]['interest'],50)
        self.assertEqual(projected[0]['principal'],rows[0]['principal'])
        self.assertAlmostEqual(sum(r['payment'] for r in projected),sum(r['payment'] for r in rows)-50,places=2)
    @patch('loan_app.services.requests.get', side_effect=requests.Timeout())
    def test_holiday_outage_uses_labeled_calculated_calendar(self, get):
        self.login()
        response=self.client.get('/api/loans/1/calendar')
        self.assertEqual(response.status_code,200)
        self.assertTrue(response.json['degraded'])
        self.assertEqual(get.call_count,1)
        self.assertEqual(len(response.json['data']),18)
        self.assertTrue(all(s['provider']=='python-holidays' for s in response.json['calendar_sources']))
        for row in response.json['data']:
            self.assertLess(date.fromisoformat(row['suggested_date']).weekday(),5)
        second=self.client.get('/api/loans/1/calendar')
        self.assertEqual(second.status_code,200)
        self.assertEqual(get.call_count,1)

    @patch('loan_app.services.requests.get',side_effect=requests.Timeout())
    def test_stale_live_cache_is_identified(self,get):
        with self.app.app_context():
            directory=Path(self.app.config['HOLIDAY_CACHE']);directory.mkdir(parents=True)
            path=directory/'PH-2026.json'
            path.write_text(json.dumps({'data':[{'date':'2026-12-25','name':'Christmas Day'}],'source':'live'}),encoding='utf-8')
            age=__import__('time').time()-2*86400;os.utime(path,(age,age))
            service=HolidayService();self.assertEqual(len(service.get_ph_holidays(2026)),1)
            self.assertEqual(service.sources[0]['source'],'stale_cache')

    @patch('loan_app.services.requests.get',side_effect=requests.Timeout())
    def test_corrupt_cache_does_not_escape_as_unhandled_error(self,get):
        with self.app.app_context():
            directory=Path(self.app.config['HOLIDAY_CACHE']);directory.mkdir(parents=True)
            (directory/'PH-2026.json').write_text(json.dumps([{'date':'bad'}]),encoding='utf-8')
            service=HolidayService();rows=service.get_ph_holidays(2026)
            self.assertGreater(len(rows),10)
            self.assertEqual(service.sources[0]['source'],'calculated')

    @patch('loan_app.services.requests.get',side_effect=requests.Timeout())
    def test_year_boundary_includes_new_year_holiday(self,get):
        with self.app.app_context():
            rows=HolidayService().annotate_schedule([{'due_date':'2027-12-31'}])
            self.assertGreaterEqual(rows[0]['suggested_date'],'2028-01-03')

    def test_non_ascii_csrf_is_a_validation_error(self):
        self.csrf()
        result=self.client.post('/api/schedule',json={},headers={'X-CSRF-Token':'é'})
        self.assertEqual(result.status_code,400)

    def test_date_normalization_and_future_loan_validation(self):
        self.login()
        for start in ('20261205','2026-W49-6','2999-01-01'):
            with self.subTest(start=start):
                self.assertEqual(self.mutate('/api/loans',dict(NEW_LOAN,start_date=start)).status_code,400)
        with self.assertRaises(ValidationError):amortization_schedule(1000,8,12,'20260101')
        with self.assertRaises(ValidationError):monthly_payment('1'*1000,8,12)

    def test_csv_duplicate_headers_rejected(self):
        with self.assertRaises(PipelineError):
            AcquireStage().run('source_id,principal,annual_rate,term_months, Principal \na,1000,9,12,0\n')

    def test_extremely_small_rate_returns_validation_error(self):
        with self.assertRaises(ValidationError):monthly_payment(1000,'1e-1000',12)
        self.assertGreater(monthly_payment(1000,'0.0001',12),0)

    def test_checkout_url_authority_is_strict(self):
        for url in ('https://user@xen.to/pay','https://xen.to:8080/pay','https://xen.to:bad/pay','https://xen.to.evil.example/pay'):
            with self.subTest(url=url),self.assertRaises(PaymentServiceError):PaymentService.validate_url(url)

    def test_invalid_unicode_form_fields_return_json_errors(self):
        self.login()
        for data in (dict(NEW_MEMBER,name='bad\ud800name'),dict(NEW_MEMBER,password='bad\ud800password')):
            self.assertEqual(self.mutate('/api/members',data).status_code,400)

    def test_invalid_unicode_csv_is_a_failed_saved_run(self):
        self.login()
        result=self.mutate('/api/pipeline-runs',{'csv':'source_id,principal,annual_rate,term_months\n\ud800,1000,9,12'})
        self.assertEqual(result.status_code,400)
        self.assertEqual(result.json['stages'][0]['status'],'failed')

    def test_checkout_permissions_checked_before_configuration(self):
        self.login('member')
        self.assertEqual(self.mutate('/api/loans/2/checkout').status_code,403)
        self.assertEqual(self.mutate('/api/loans/99999/checkout').status_code,404)

    @patch('loan_app.services.requests.get')
    def test_pending_expiry_refresh_unblocks_manual_payment(self,get):
        self.login()
        self.app.config.update(XENDIT_SECRET_KEY='xnd_development_unit',XENDIT_CALLBACK_TOKEN='test-token')
        with self.app.app_context(),connect() as db:
            db.execute("INSERT INTO payment_requests(loan_id,provider_id,reference,amount,status) VALUES(1,'ps-refresh','REFRESH-ORDER',100,'ACTIVE')")
        payment={'amount':10,'paid_on':today().isoformat(),'reference':'MAN-AFTER-REFRESH'}
        self.assertEqual(self.mutate('/api/loans/1/payments',payment).status_code,409)
        get.return_value.json.return_value={'payment_session_id':'ps-refresh','reference_id':'REFRESH-ORDER','amount':100,'currency':'PHP','country':'PH','status':'EXPIRED'}
        result=self.mutate('/api/loans/1/checkout/refresh')
        self.assertEqual(result.status_code,200);self.assertEqual(result.json['status'],'EXPIRED')
        self.assertEqual(self.mutate('/api/loans/1/payments',payment).status_code,201)

    @patch('loan_app.services.requests.get')
    def test_refresh_completion_and_webhook_remain_idempotent(self,get):
        self.login();self.app.config.update(XENDIT_SECRET_KEY='xnd_development_unit',XENDIT_CALLBACK_TOKEN='test-token')
        before=self.client.get('/api/loans/1').json['paid']
        with self.app.app_context(),connect() as db:
            db.execute("INSERT INTO payment_requests(loan_id,provider_id,reference,amount,status) VALUES(1,'ps-refresh','REFRESH-ORDER',100,'ACTIVE')")
        get.return_value.json.return_value={'payment_session_id':'ps-refresh','reference_id':'REFRESH-ORDER','amount':100,'currency':'PHP','country':'PH','status':'COMPLETED'}
        self.assertEqual(self.mutate('/api/loans/1/checkout/refresh').json['status'],'COMPLETED')
        event={'event':'payment_session.completed','data':{'payment_session_id':'ps-refresh'}}
        self.assertEqual(self.client.post('/xendit/webhook',json=event,headers={'x-callback-token':'test-token'}).status_code,200)
        self.assertEqual(self.client.get('/api/loans/1').json['paid'],before+100)

    def test_no_pending_refresh_and_non_ascii_webhook_token(self):
        self.login()
        self.assertEqual(self.mutate('/api/loans/1/checkout/refresh').json['status'],'NO_PENDING_SESSION')
        self.app.config['XENDIT_CALLBACK_TOKEN']='ascii-token'
        self.assertEqual(self.client.post('/xendit/webhook',json={},headers={'x-callback-token':'é'}).status_code,401)

    @patch('loan_app.services.requests.get')
    def test_provider_unknown_status_and_invalid_identifier_rejected(self,get):
        self.app.config.update(XENDIT_SECRET_KEY='xnd_development_unit',XENDIT_CALLBACK_TOKEN='test-token')
        with self.app.app_context():
            service=PaymentService()
            with self.assertRaises(PaymentServiceError):service.verify_session('ps-../../x','ORDER',100)
            get.return_value.json.return_value={'payment_session_id':'ps-one','reference_id':'ORDER','amount':100,'currency':'PHP','country':'PH','status':'MADE-UP'}
            with self.assertRaises(PaymentServiceError):service.verify_session('ps-one','ORDER',100)


class SettingsTests(unittest.TestCase):
    def test_local_secret_survives_app_restart(self):
        with tempfile.TemporaryDirectory() as directory:
            config={'DATABASE':Path(directory)/'local.db','LOAD_SAMPLES':False,'APP_ENV':'development','SECRET_KEY':None}
            first=create_app(config);second=create_app(config)
            self.assertEqual(first.secret_key,second.secret_key)
            self.assertGreaterEqual(len(first.secret_key),32)

    def test_production_rejects_missing_secret_and_insecure_cookie(self):
        for config in ({'SECRET_KEY':None,'SESSION_COOKIE_SECURE':True},
                       {'SECRET_KEY':'x'*40,'SESSION_COOKIE_SECURE':False}):
            with self.subTest(config=config),self.assertRaises(RuntimeError):
                create_app(dict(config,APP_ENV='production',LOAD_SAMPLES=False))

    @patch('loan_app.clock.datetime')
    def test_business_date_is_in_manila(self,clock):
        from loan_app.clock import MANILA
        utc=datetime(2026,12,5,18,0,tzinfo=timezone.utc)
        clock.now.return_value=utc.astimezone(MANILA)
        self.assertEqual(today(),date(2026,12,6))
        clock.now.assert_called_once_with(MANILA)
