"""Backend-only HTTP integrations, bounded timeouts and a persistent holiday cache."""
from datetime import date, timedelta
from pathlib import Path
from time import time
from urllib.parse import urlparse
import json
import logging
import re
import uuid
import holidays as holiday_rules
import requests

from flask import current_app
from config import BASE_DIR
from .calculations import ValidationError, decimal_number


class HolidayServiceError(Exception):
    """The provider did not return usable holiday data."""


class PaymentServiceError(Exception):
    """Test checkout could not be safely created or verified."""


class HolidayService:
    def __init__(self, cache_dir=None):
        self._cache_dir = Path(cache_dir or current_app.config.get('HOLIDAY_CACHE', BASE_DIR / 'instance' / 'holidays'))
        self._fallback = current_app.config.get('HOLIDAY_FALLBACK', True)
        self._remote_unavailable = False
        self.sources = []

    @staticmethod
    def _validate(rows, year):
        if not isinstance(rows, list) or not rows or len(rows) > 732:
            raise ValueError('Expected a nonempty bounded holiday list')
        result = []
        for entry in rows:
            if not isinstance(entry, dict):
                raise ValueError('Invalid holiday entry')
            day = date.fromisoformat(entry['date'])
            name = entry['name']
            if (day.year != year or day.isoformat() != entry['date']
                    or not isinstance(name, str) or not name.strip() or len(name) > 500):
                raise ValueError('Invalid holiday')
            result.append({'date': day.isoformat(), 'name': name})
        return sorted(result, key=lambda row: row['date'])

    def _record_source(self, year, source, provider, warning=''):
        self.sources.append(dict(year=year, source=source, provider=provider, warning=warning))

    def _save(self, path, payload):
        temporary = path.with_suffix('.' + uuid.uuid4().hex + '.tmp')
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            temporary.write_text(json.dumps(payload), encoding='utf-8')
            temporary.replace(path)
        except OSError:
            logging.getLogger(__name__).warning('Holiday response could not be cached.')
        finally:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass

    def get_ph_holidays(self, year):
        if isinstance(year, bool) or not isinstance(year, int) or not 2020 <= year <= 2100:
            raise ValidationError('Holiday year must be from 2020 to 2100.')
        cache = self._cache_dir / f'PH-{year}.json'
        cached = None
        age = float('inf')
        try:
            if cache.exists():
                age = max(0, time() - cache.stat().st_mtime)
                raw = json.loads(cache.read_text(encoding='utf-8'))
                cached = raw if isinstance(raw, dict) else {'data': raw, 'provider': 'Nager.Holidays v4', 'source': 'live'}
                cached['data'] = self._validate(cached['data'], year)
                if cached.get('source') == 'live' and age < 86400:
                    self._record_source(year, 'cache', 'Nager.Holidays v4')
                    return cached['data']
                if cached.get('source') == 'calculated' and age < 300 and self._fallback:
                    self._remote_unavailable = True
                    self._record_source(year, 'calculated_cache', 'python-holidays', cached.get('warning', 'Calculated calendar.'))
                    return cached['data']
        except (OSError, ValueError, KeyError, TypeError, AttributeError):
            cached = None
        failure = None
        try:
            if self._remote_unavailable:
                raise HolidayServiceError('Provider already unavailable during this lookup.')
            response = requests.get(f'https://nagerholidays.com/api/v4/Holidays/PH/{year}', timeout=5)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, list):
                raise ValueError('Expected a holiday list')
            for entry in data:
                if not isinstance(entry, dict):
                    raise ValueError('Invalid holiday entry')
            rows = self._validate([entry for entry in data if entry.get('nationalHoliday', True)
                                   and 'Public' in entry.get('holidayTypes', ['Public'])], year)
        except (requests.RequestException, ValueError, KeyError, TypeError, HolidayServiceError) as exc:
            failure = exc
            self._remote_unavailable = True
        else:
            self._save(cache, {'data': rows, 'provider': 'Nager.Holidays v4', 'source': 'live'})
            self._record_source(year, 'live', 'Nager.Holidays v4')
            return rows
        if not self._fallback:
            raise HolidayServiceError('Holiday calendar is unavailable. Dates remain unadjusted; please retry.') from failure
        if cached and cached.get('source') == 'live' and age < 30 * 86400:
            warning = 'Holiday provider unavailable; using a previously fetched calendar. Confirm special proclamations.'
            self._record_source(year, 'stale_cache', 'Nager.Holidays v4', warning)
            return cached['data']
        try:
            calendar = holiday_rules.country_holidays('PH', years=year, language='en_US', expand=False)
            rows = self._validate([{'date': day.isoformat(), 'name': name} for day, name in calendar.items()], year)
        except (ValueError, KeyError, TypeError, NotImplementedError) as exc:
            raise HolidayServiceError('Both holiday sources are unavailable. Contract dates remain unchanged.') from exc
        warning = 'Using a calculated Philippine holiday calendar. Special or future proclaimed dates may differ; verify before collection.'
        self._save(cache, {'data': rows, 'provider': 'python-holidays', 'source': 'calculated', 'warning': warning})
        self._record_source(year, 'calculated', 'python-holidays', warning)
        return rows

    def annotate_schedule(self, schedule):
        holidays = {}
        years = {date.fromisoformat(row['due_date']).year for row in schedule}
        for year in sorted(years):
            holidays.update({h['date']: h['name'] for h in self.get_ph_holidays(year)})
        annotated = []
        for row in schedule:
            original = date.fromisoformat(row['due_date'])
            adjusted = original
            while True:
                if adjusted.year not in years:
                    holidays.update({h['date']: h['name'] for h in self.get_ph_holidays(adjusted.year)})
                    years.add(adjusted.year)
                if adjusted.weekday() < 5 and adjusted.isoformat() not in holidays:
                    break
                adjusted += timedelta(days=1)
            annotated.append(dict(row, suggested_date=adjusted.isoformat(),
                                  holiday=holidays.get(original.isoformat(), ''),
                                  shifted=adjusted != original))
        return annotated


class PaymentService:
    def __init__(self):
        self.__key = current_app.config.get('XENDIT_SECRET_KEY', '')
        if not self.__key.startswith('xnd_development_'):
            raise PaymentServiceError('Xendit test credentials are not configured. Use a test-mode key only.')
        if not current_app.config.get('XENDIT_CALLBACK_TOKEN'):
            raise PaymentServiceError('Configure the test webhook verification token first.')

    @staticmethod
    def validate_url(url):
        if not isinstance(url, str):
            raise PaymentServiceError('Provider returned an invalid checkout URL.')
        try:
            parsed = urlparse(url)
            host = parsed.hostname or ''
            allowed = (parsed.scheme == 'https' and not parsed.username and not parsed.password
                       and parsed.port in {None, 443}
                       and host in {'xen.to', 'dev.xen.to', 'checkout.xendit.co', 'checkout-staging.xendit.co'})
        except ValueError as exc:
            raise PaymentServiceError('Provider returned an invalid checkout URL.') from exc
        if not allowed:
            raise PaymentServiceError('Provider returned an unexpected checkout URL.')
        return url

    @staticmethod
    def valid_session_id(provider_id):
        return isinstance(provider_id, str) and re.fullmatch(r'ps-[A-Za-z0-9-]{1,80}', provider_id) is not None

    def create_checkout(self, loan, amount, reference):
        # Inline customer objects create a new provider customer, so each checkout needs a unique reference.
        payload = {'reference_id': reference, 'session_type': 'PAY', 'mode': 'PAYMENT_LINK',
                   'amount': float(amount), 'currency': 'PHP', 'country': 'PH',
                   'customer': {'reference_id': reference, 'type': 'INDIVIDUAL',
                                'individual_detail': {'given_names': 'Demo', 'surname': 'Member'}},
                   'description': f'Academic TEST loan LN-{loan["id"]:04d} installment',
                   'capture_method': 'AUTOMATIC'}
        try:
            response = requests.post('https://api.xendit.co/sessions', json=payload,
                                     auth=(self.__key, ''), timeout=10)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError('Invalid payment session response')
            self.validate_url(data['payment_link_url'])
            if not self.valid_session_id(data['payment_session_id']):
                raise ValueError('Invalid session ID')
            return data
        except (requests.RequestException, KeyError, ValueError, TypeError) as exc:
            raise PaymentServiceError('Xendit test checkout is unavailable. No payment has been posted.') from exc

    def verify_session(self, provider_id, expected_reference, expected_amount):
        if not self.valid_session_id(provider_id):
            raise PaymentServiceError('Invalid payment session identifier.')
        try:
            response = requests.get(f'https://api.xendit.co/sessions/{provider_id}',
                                    auth=(self.__key, ''), timeout=10)
            response.raise_for_status()
            data = response.json()
            if not isinstance(data, dict):
                raise ValueError('Invalid payment session response')
            if (data.get('payment_session_id') != provider_id or data.get('reference_id') != expected_reference
                    or data.get('currency') != 'PHP' or data.get('country') != 'PH'
                    or decimal_number(data.get('amount')) != expected_amount):
                raise ValueError('Payment details do not match')
            status = data.get('status')
            if status not in {'ACTIVE', 'COMPLETED', 'EXPIRED', 'CANCELED'}:
                raise ValueError('Invalid payment session status')
            return status
        except (requests.RequestException, ValueError, TypeError) as exc:
            raise PaymentServiceError('The test payment could not be verified with Xendit. Retry the webhook.') from exc
