"""Resource-oriented JSON API consumed by the application pages."""
from datetime import date
from decimal import Decimal
import hmac
import json
import uuid

from flask import Blueprint, abort, current_app, g, jsonify, request
from werkzeug.security import generate_password_hash

from config import BASE_DIR
from pipeline.run import execute_pipeline
from .auth import signed, admin_only, owns, can, permission_required
from .calculations import Loan, ValidationError, money, add_months
from .db import connect
from .domain import (account, portfolio, member_fields, loan_fields, record_payment, ConflictError, uncollected_schedule,
                     share_ledger, record_share, submit_application, review_application, application_list,
                     report_date, delinquent_report, post_once)
from .services import HolidayService, PaymentService, PaymentServiceError
from .clock import today
from .payments import apply_verified_status

api = Blueprint('api', __name__)


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise ValidationError('Request body must be a JSON object.')
    return data


def find_loan(db, loan_id):
    loan = account(db, loan_id)
    if loan is None:
        abort(404, 'Loan not found.')
    owns(loan)
    return loan


@api.get('/api/dashboard')
@signed
def dashboard():
    with connect() as db:
        rows = portfolio(db, g.user['member_id'] if g.user['role'] == 'member' else None)
        members = 1 if g.user['role'] == 'member' else db.execute('SELECT COUNT(*) FROM members').fetchone()[0]
        payments = [p for loan in rows for p in loan['payments']]
    monthly = {}
    for payment in payments:
        key = payment['paid_on'][:7]
        monthly[key] = monthly.get(key, Decimal('0')) + money(payment['amount'])
    purposes = {}
    for loan in rows:
        purposes[loan['purpose']] = purposes.get(loan['purpose'], 0) + loan['principal']
    first_month = today().replace(day=1)
    projections = []
    uncollected = [s for loan in rows for s in uncollected_schedule(loan)]
    for offset in range(6):
        month_date = date.fromisoformat(add_months(first_month, offset))
        key = month_date.isoformat()[:7]
        installments = [s for s in uncollected if s['due_date'].startswith(key)]
        projections.append({'month': key, 'label': month_date.strftime('%b %y'),
                            'principal': round(sum(s['principal'] for s in installments), 2),
                            'interest': round(sum(s['interest'] for s in installments), 2)})
    return jsonify(members=members, loans=len(rows), projections=projections, principal=round(sum(r['principal'] for r in rows), 2),
                   paid=round(sum(r['paid'] for r in rows), 2), balance=round(sum(r['balance'] for r in rows), 2),
                   total_repayable=round(sum(r['total_repayable'] for r in rows), 2),
                   monthly_collections=[{'month': k, 'amount': float(v)} for k, v in sorted(monthly.items())],
                   purposes=purposes)


@api.route('/api/members', methods=['GET', 'POST'])
@permission_required('view_members')
def members():
    if request.method == 'POST' and not can('manage_members'):
        abort(403, 'Only the bookkeeper or administrator may register members.')
    with connect() as db:
        if request.method == 'GET':
            return jsonify(data=[dict(r) for r in db.execute('SELECT * FROM members ORDER BY id DESC')])
        fields = member_fields(body(), require_password=True)
        password = fields.pop('password')
        cursor = db.execute('''INSERT INTO members(member_no,name,email,phone,address,joined)
                               VALUES(:member_no,:name,:email,:phone,:address,:joined)''', dict(fields,joined=today().isoformat()))
        member_id = cursor.lastrowid
        db.execute('INSERT INTO users(email,name,password_hash,role,member_id) VALUES(?,?,?,?,?)',
                   (fields['email'], fields['name'], generate_password_hash(password), 'member', member_id))
        return jsonify(id=member_id, **fields), 201


@api.route('/api/staff', methods=['GET', 'POST'])
@admin_only
def staff():
    with connect() as db:
        if request.method == 'GET':
            return jsonify(data=[dict(row) for row in db.execute(
                "SELECT id,name,email,role FROM users WHERE role!='member' ORDER BY role,name")])
        data = body()
        role = data.get('role')
        if role not in ('admin', 'bookkeeper', 'loan_officer'):
            raise ValidationError('Choose Administrator, Bookkeeper or Loan Officer.')
        fields = member_fields(dict(data, member_no='STAFF', phone='', address=''), require_password=True)
        cursor = db.execute('INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,?)',
                            (fields['name'], fields['email'], generate_password_hash(fields['password']), role))
        return jsonify(id=cursor.lastrowid, name=fields['name'], email=fields['email'], role=role), 201


@api.route('/api/members/<int:member_id>', methods=['GET', 'PUT', 'DELETE'])
@permission_required('view_members')
def member(member_id):
    if request.method != 'GET' and not can('manage_members'):
        abort(403, 'Only the bookkeeper or administrator may change member records.')
    with connect() as db:
        if request.method != 'GET':
            db.execute('BEGIN IMMEDIATE')
        row = db.execute('SELECT * FROM members WHERE id=?', (member_id,)).fetchone()
        if row is None:
            abort(404, 'Member not found.')
        if request.method == 'GET':
            return jsonify(dict(row))
        if request.method == 'DELETE':
            if any(db.execute(f'SELECT 1 FROM {table} WHERE member_id=?', (member_id,)).fetchone()
                   for table in ('loans', 'share_entries', 'loan_applications')):
                raise ConflictError('Members with loan, application or share-capital history cannot be deleted. Their records must be preserved.')
            db.execute('DELETE FROM members WHERE id=?', (member_id,))
            return '', 204
        fields = member_fields(body())
        db.execute('''UPDATE members SET member_no=:member_no,name=:name,email=:email,
                      phone=:phone,address=:address WHERE id=:id''', dict(fields, id=member_id))
        db.execute('UPDATE users SET name=?,email=? WHERE member_id=?', (fields['name'], fields['email'], member_id))
        return jsonify(id=member_id, **fields)


@api.route('/api/loans', methods=['GET', 'POST'])
@signed
def loans():
    if request.method == 'POST' and not can('review_loans'):
        abort(403, 'Only the loan officer or administrator may create loan accounts.')
    with connect() as db:
        if request.method == 'GET':
            rows = portfolio(db, g.user['member_id'] if g.user['role'] == 'member' else None)
            return jsonify(data=[{k: v for k, v in r.items() if k not in {'schedule', 'payments', 'activity'}} for r in rows])
        db.execute('BEGIN IMMEDIATE')
        application_id = submit_application(db, body(), g.user['id'])
        reviewed = review_application(db, application_id, {'decision': 'approved'}, g.user['id'])
        return jsonify(account(db, reviewed['loan_id'])), 201


@api.route('/api/members/<int:member_id>/shares', methods=['GET', 'POST'])
@signed
def shares(member_id):
    owns({'member_id': member_id})
    if request.method == 'POST' and not can('post_capital'):
        abort(403, 'Only the bookkeeper or administrator may post share capital.')
    with connect() as db:
        if request.method == 'POST':
            db.execute('BEGIN IMMEDIATE')
        ledger = share_ledger(db, member_id)
        if ledger is None:
            abort(404, 'Member not found.')
        if request.method == 'GET':
            return jsonify(ledger)
        data = body()
        return jsonify(post_once(db, g.user['id'], 'share', member_id, data,
                                 lambda: record_share(db, member_id, data, g.user['id']))), 201


@api.route('/api/loan-applications', methods=['GET', 'POST'])
@signed
def loan_applications():
    if request.method == 'POST' and not can('submit_application'):
        abort(403, 'Members submit their own applications for loan-officer review.')
    with connect() as db:
        if request.method == 'GET':
            return jsonify(data=application_list(db, g.user['member_id'] if g.user['role'] == 'member' else None))
        data = body()
        if g.user['role'] == 'member':
            if str(data.get('member_id', g.user['member_id'])) != str(g.user['member_id']):
                abort(403, 'Apply only for your own member account.')
            data = dict(data, member_id=g.user['member_id'])
        db.execute('BEGIN IMMEDIATE')
        application_id = submit_application(db, data, g.user['id'])
        return jsonify(id=application_id, status='pending'), 201


@api.get('/api/loan-applications/<int:application_id>')
@signed
def loan_application(application_id):
    with connect() as db:
        row = db.execute('SELECT * FROM loan_applications WHERE id=?', (application_id,)).fetchone()
    if row is None:
        abort(404, 'Loan application not found.')
    owns(row)
    return jsonify(dict(row))


@api.post('/api/loan-applications/<int:application_id>/review')
@permission_required('review_loans')
def review_loan_application(application_id):
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if not db.execute('SELECT 1 FROM loan_applications WHERE id=?', (application_id,)).fetchone():
            abort(404, 'Loan application not found.')
        return jsonify(review_application(db, application_id, body(), g.user['id']))


@api.get('/api/reports/delinquent')
@permission_required('view_reports')
def delinquent_loans():
    with connect() as db:
        result = delinquent_report(db, report_date(request.args.get('as_of')))
    return jsonify(result)


@api.route('/api/loans/<int:loan_id>', methods=['GET', 'PUT', 'DELETE'])
@signed
def loan(loan_id):
    with connect() as db:
        if request.method != 'GET':
            db.execute('BEGIN IMMEDIATE')
        existing = find_loan(db, loan_id)
        if request.method == 'GET':
            return jsonify(existing)
        if not can('review_loans'):
            abort(403, 'Only the loan officer or administrator may change loan accounts.')
        if existing['payments'] or db.execute('SELECT 1 FROM payment_requests WHERE loan_id=?', (loan_id,)).fetchone():
            raise ConflictError('A loan with payment or checkout history cannot be edited or deleted.')
        if request.method == 'DELETE':
            db.execute('DELETE FROM loans WHERE id=?', (loan_id,))
            return '', 204
        fields = loan_fields(body())
        if not db.execute("SELECT 1 FROM members WHERE id=? AND status='active'", (fields['member_id'],)).fetchone():
            raise ValidationError('Choose an existing active member.')
        db.execute('''UPDATE loans SET member_id=:member_id,principal=:principal,annual_rate=:annual_rate,
                      term_months=:term_months,purpose=:purpose,start_date=:start_date WHERE id=:id''', dict(fields, id=loan_id))
        return jsonify(account(db, loan_id))


@api.route('/api/loans/<int:loan_id>/payments', methods=['GET', 'POST'])
@signed
def payments(loan_id):
    with connect() as db:
        if request.method != 'GET':
            db.execute('BEGIN IMMEDIATE')
        existing = find_loan(db, loan_id)
        if request.method == 'GET':
            return jsonify(data=existing['payments'])
        if not can('post_payments'):
            abort(403, 'Only the bookkeeper or administrator may post manual ledger entries.')
        data = body()
        return jsonify(post_once(db, g.user['id'], 'payment', loan_id, data,
                                 lambda: record_payment(db, loan_id, data))), 201


@api.post('/api/schedule')
def schedule():
    data = body()
    loan = Loan(0, data.get('principal'), data.get('annual_rate'), data.get('months'))
    rows = loan.schedule(data.get('start_date'))
    return jsonify(monthly_payment=float(loan.payment()), schedule=rows,
                   total_repayable=round(sum(r['payment'] for r in rows), 2),
                   interest_total=round(sum(r['interest'] for r in rows), 2))


@api.get('/api/holidays/<int:year>')
@signed
def holidays(year):
    service = HolidayService()
    data = service.get_ph_holidays(year)
    return jsonify(data=data, calendar_sources=service.sources, cache_ttl_hours=24)


@api.get('/api/loans/<int:loan_id>/calendar')
@signed
def calendar(loan_id):
    with connect() as db:
        loan = find_loan(db, loan_id)
    service = HolidayService()
    rows = service.annotate_schedule(loan['schedule'])
    warnings = list(dict.fromkeys(s['warning'] for s in service.sources if s.get('warning')))
    return jsonify(data=rows, calendar_sources=service.sources, degraded=bool(warnings),
                   note='Suggested collection dates only. Contractual dates and interest are unchanged.'
                        + (' ' + ' '.join(warnings) if warnings else ''))


@api.route('/api/pipeline-runs', methods=['GET', 'POST'])
@permission_required('run_pipeline')
def pipeline_runs():
    if request.method == 'GET':
        with connect() as db:
            row = db.execute('SELECT * FROM pipeline_runs ORDER BY id DESC LIMIT 1').fetchone()
        return jsonify(data=dict(json.loads(row['result_json']), id=row['id'], created_at=row['created_at']) if row else None)
    data = body()
    content = data.get('csv') if 'csv' in data else (BASE_DIR / 'data/raw/loans.csv').read_text(encoding='utf-8')
    result = execute_pipeline(content, source='CSV upload' if 'csv' in data else 'included sample CSV')
    return jsonify(result), 201 if result['status'] == 'done' else 400


@api.get('/api/pipeline-records')
@permission_required('run_pipeline')
def pipeline_records():
    with connect() as db:
        rows = [dict(r) for r in db.execute('SELECT * FROM pipeline_records ORDER BY source_id')]
    return jsonify(data=rows)


@api.post('/api/loans/<int:loan_id>/checkout')
@permission_required('checkout')
def checkout(loan_id):
    body()  # JSON object required; amount is always recomputed from the stored ledger.
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        loan = find_loan(db, loan_id)
        service = PaymentService()
        if date.fromisoformat(loan['start_date']) > today():
            raise ConflictError('This loan has not started yet.')
        if loan['next_payment'] <= 0:
            raise ConflictError('This loan is already fully paid.')
        pending = db.execute("SELECT * FROM payment_requests WHERE loan_id=? AND status='ACTIVE'", (loan_id,)).fetchone()
        if pending:
            return jsonify(id=pending['id'], checkout_url=service.validate_url(pending['checkout_url']),
                           amount=pending['amount'], status='ACTIVE')
        reference = f'COOP-{loan_id}-{uuid.uuid4().hex[:20]}'
        response = service.create_checkout(loan, money(loan['next_payment']), reference)
        cursor = db.execute('''INSERT INTO payment_requests(loan_id,provider_id,reference,amount,status,checkout_url)
                               VALUES(?,?,?,?,?,?)''', (loan_id, response['payment_session_id'], reference,
                                                      loan['next_payment'], 'ACTIVE', response['payment_link_url']))
        return jsonify(id=cursor.lastrowid, checkout_url=response['payment_link_url'],
                       amount=loan['next_payment'], status='ACTIVE'), 201


@api.get('/api/loans/<int:loan_id>/payment-requests')
@signed
def payment_requests(loan_id):
    with connect() as db:
        find_loan(db, loan_id)
        rows = [dict(r) for r in db.execute('SELECT * FROM payment_requests WHERE loan_id=? ORDER BY id DESC', (loan_id,))]
    return jsonify(data=rows)


@api.post('/api/loans/<int:loan_id>/checkout/refresh')
@permission_required('checkout')
def refresh_checkout(loan_id):
    body()
    with connect() as db:
        find_loan(db, loan_id)
        pending = db.execute("SELECT * FROM payment_requests WHERE loan_id=? AND status='ACTIVE' ORDER BY id DESC LIMIT 1", (loan_id,)).fetchone()
    if not pending:
        return jsonify(status='NO_PENDING_SESSION', message='There is no pending checkout to refresh.')
    status = PaymentService().verify_session(pending['provider_id'], pending['reference'], money(pending['amount']))
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        status = apply_verified_status(db, pending, status)
    return jsonify(status=status, message='Provider status verified. Refreshing the ledger.')


@api.post('/xendit/webhook')
def webhook():
    expected = current_app.config['XENDIT_CALLBACK_TOKEN']
    supplied = request.headers.get('x-callback-token', '')
    if not expected or not hmac.compare_digest(supplied.encode('utf-8'), expected.encode('utf-8')):
        return jsonify(error='Invalid webhook verification token.'), 401
    event = body()
    data = event.get('data')
    if not isinstance(data, dict):
        raise ValidationError('Webhook requires a data object.')
    # The dashboard's legacy test payload uses id; current API events use payment_session_id.
    provider_id = data.get('payment_session_id') or data.get('id')
    if (data.get('payment_session_id') is not None and data.get('id') is not None
            and data['payment_session_id'] != data['id']):
        raise ValidationError('Webhook session identifiers do not match.')
    if not PaymentService.valid_session_id(provider_id):
        raise ValidationError('Webhook requires a valid payment session identifier.')
    with connect() as db:
        pending = db.execute('SELECT * FROM payment_requests WHERE provider_id=?', (provider_id,)).fetchone()
    if pending is None:
        # Dashboard delivery probes and other integrations have no local checkout.
        # Acknowledge receipt only: never create requests or credit an unknown session.
        current_app.logger.info('Ignored Xendit notification for an unregistered test session.')
        return jsonify(ok=True, ignored=True, reason='unregistered_session')
    if event.get('event') not in {'payment_session.completed', 'payment_session.expired', 'payment_session.canceled'}:
        return jsonify(ok=True, ignored=True)
    status = PaymentService().verify_session(provider_id, pending['reference'], money(pending['amount']))
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        status = apply_verified_status(db, pending, status)
    return jsonify(ok=True, status=status)
