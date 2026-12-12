from datetime import date
from decimal import Decimal
import csv
import io
import secrets

from flask import Blueprint, abort, current_app, flash, g, redirect, render_template, request, send_file, session, url_for
from werkzeug.security import check_password_hash

from config import BASE_DIR
from .auth import signed, admin_only, owns, permission_required
from .calculations import money
from .db import connect
from .domain import account, portfolio, share_ledger, application_list, report_date, delinquent_report, loan_activity
from .clock import today

web = Blueprint('web', __name__)


@web.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        with connect() as db:
            user = db.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
        password = request.form.get('password', '')
        try:
            password.encode('utf-8')
            valid_password = len(password) <= 128 and user and check_password_hash(user['password_hash'], password)
        except UnicodeError:
            valid_password = False
        if valid_password:
            session.clear()
            session['user_id'] = user['id']
            session['csrf_token'] = secrets.token_hex(32)
            session.permanent = True
            return redirect(url_for('web.home'))
        flash('Email or password is incorrect. Please try again.', 'error')
    return render_template('login.html')


@web.post('/logout')
def logout():
    session.clear()
    return redirect(url_for('web.login'))


@web.get('/')
@signed
def home():
    with connect() as db:
        rows = portfolio(db, g.user['member_id'] if g.user['role'] == 'member' else None)
        member_count = 1 if g.user['role'] == 'member' else db.execute('SELECT COUNT(*) FROM members').fetchone()[0]
    stats = dict(members=member_count, loans=len(rows), balance=sum(r['balance'] for r in rows),
                 principal=sum(r['principal'] for r in rows), paid=sum(r['paid'] for r in rows),
                 total_repayable=sum(r['total_repayable'] for r in rows))
    activity = sorted([dict(p, name=r['name'], member_no=r['member_no']) for r in rows for p in r['payments']],
                      key=lambda p: (p['paid_on'], p['id']), reverse=True)[:5]
    return render_template('home.html', counts=stats, recent=rows[:5], activity=activity,
                           collection_percent=round(stats['paid']/stats['total_repayable']*100, 1) if rows else 0,
                           today=today())


@web.get('/members')
@permission_required('view_members')
def members():
    search = request.args.get('q', '').strip()[:100]
    with connect() as db:
        rows = db.execute('''SELECT m.*,(SELECT COUNT(*) FROM loans l WHERE l.member_id=m.id) loan_count,
                            COALESCE((SELECT SUM(CASE entry_type WHEN 'contribution' THEN amount ELSE -amount END)
                                      FROM share_entries s WHERE s.member_id=m.id),0) share_capital
                            FROM members m WHERE m.name LIKE ? OR m.member_no LIKE ? OR m.email LIKE ?
                            ORDER BY m.id DESC''', (f'%{search}%',)*3).fetchall()
    return render_template('members.html', members=rows, search=search)


@web.get('/members/new')
@permission_required('manage_members')
def new_member():
    return render_template('member_form.html', member=None)


@web.get('/staff')
@admin_only
def staff():
    with connect() as db:
        rows = [dict(row) for row in db.execute(
            "SELECT id,name,email,role FROM users WHERE role!='member' ORDER BY role,name")]
    return render_template('staff.html', staff=rows)


@web.get('/members/<int:member_id>/edit')
@permission_required('manage_members')
def edit_member(member_id):
    with connect() as db:
        member = db.execute('SELECT * FROM members WHERE id=?', (member_id,)).fetchone()
    if member is None:
        abort(404, 'Member not found.')
    return render_template('member_form.html', member=member)


@web.get('/loans')
@signed
def loans():
    search = request.args.get('q', '').strip().lower()[:100]
    status = request.args.get('status', '')
    with connect() as db:
        rows = portfolio(db, g.user['member_id'] if g.user['role'] == 'member' else None)
    if search:
        rows = [r for r in rows if search in f'{r["name"]} {r["member_no"]} LN-{r["id"]:04d} {r["purpose"]}'.lower()]
    if status in {'active', 'paid'}:
        rows = [r for r in rows if r['status'] == status]
    return render_template('loans.html', loans=rows, search=search, status=status,
                           activity=loan_activity(rows),
                           balance=float(sum((money(r['balance']) for r in rows), Decimal('0'))))


@web.route('/loans/new')
@web.route('/loan/<int:loan_id>/edit')
@permission_required('review_loans')
def loan_form(loan_id=None):
    with connect() as db:
        members = db.execute("SELECT * FROM members WHERE status='active' ORDER BY name").fetchall()
        loan = account(db, loan_id) if loan_id else None
        if loan_id and loan is None:
            abort(404, 'Loan not found.')
        if loan and (loan['payments'] or db.execute('SELECT 1 FROM payment_requests WHERE loan_id=?', (loan_id,)).fetchone()):
            abort(409, 'Loan terms are locked after payment or checkout history has been recorded.')
    return render_template('loan_form.html', members=members, loan=loan, today=today().isoformat())


@web.get('/share-capital')
@signed
def share_capital():
    with connect() as db:
        if g.user['role'] == 'member':
            member_id = g.user['member_id']
            if request.args.get('member_id') and request.args['member_id'] != str(member_id):
                abort(403, 'View only your own share capital.')
            members = db.execute('SELECT * FROM members WHERE id=?', (member_id,)).fetchall()
        else:
            members = db.execute('SELECT * FROM members ORDER BY name').fetchall()
            raw_id = request.args.get('member_id')
            if raw_id is not None and (not raw_id.isascii() or not raw_id.isdigit() or len(raw_id) > 10):
                abort(400, 'Choose a valid member.')
            member_id = int(raw_id) if raw_id is not None else members[0]['id'] if members else None
        ledger = share_ledger(db, member_id) if member_id is not None else None
        if member_id is not None and ledger is None:
            abort(404, 'Member not found.')
    return render_template('share_capital.html', members=members, ledger=ledger, today=today().isoformat())


@web.get('/applications')
@signed
def applications():
    with connect() as db:
        rows = application_list(db, g.user['member_id'] if g.user['role'] == 'member' else None)
    return render_template('applications.html', applications=rows, today=today().isoformat())


@web.get('/applications/new')
@permission_required('submit_application')
def application_form():
    with connect() as db:
        members = db.execute("SELECT * FROM members WHERE status='active'" +
                             (' AND id=?' if g.user['role'] == 'member' else '') + ' ORDER BY name',
                             (g.user['member_id'],) if g.user['role'] == 'member' else ()).fetchall()
    return render_template('loan_form.html', members=members, loan=None, application_mode=True, today=today().isoformat())


@web.get('/loan/<int:loan_id>')
@signed
def loan_detail(loan_id):
    with connect() as db:
        loan = account(db, loan_id)
        if loan is None:
            abort(404, 'Loan not found.')
        owns(loan)
        requests = [dict(r) for r in db.execute('SELECT * FROM payment_requests WHERE loan_id=? ORDER BY id DESC', (loan_id,))]
    return render_template('loan_detail.html', loan=loan, requests=requests,
                           editable=not loan['payments'] and not requests,
                           has_pending=any(r['status']=='ACTIVE' for r in requests), now=today().isoformat())


@web.get('/reports')
@permission_required('view_reports')
def reports():
    as_of = report_date(request.args.get('as_of'))
    with connect() as db:
        rows = portfolio(db)
        delinquent = delinquent_report(db, as_of)
    summary = dict(loans=len(rows), total_principal=sum(r['principal'] for r in rows),
                   paid=sum(r['paid'] for r in rows), balance=sum(r['balance'] for r in rows))
    return render_template('reports.html', rows=rows, summary=summary, delinquent=delinquent, report_today=today().isoformat())


def csv_safe(value):
    # Spreadsheet formula injection is possible even in text columns.
    if isinstance(value, str) and value.lstrip().startswith(('=', '+', '-', '@')):
        return "'" + value
    return value


@web.get('/reports.csv')
@permission_required('view_reports')
def report_csv():
    as_of = report_date(request.args.get('as_of'))
    overdue_only = request.args.get('view') == 'delinquent'
    with connect() as db:
        rows = delinquent_report(db, as_of)['data'] if overdue_only else portfolio(db)
    output = io.StringIO(newline='')
    writer = csv.writer(output)
    keys = ('id', 'member_no', 'name', 'arrears', 'overdue_installments', 'oldest_due_date', 'days_past_due', 'aging_bucket', 'paid_as_of', 'balance_as_of') if overdue_only else (
        'id', 'member_no', 'name', 'principal', 'annual_rate', 'term_months', 'total_repayable', 'paid', 'balance', 'status')
    writer.writerow(['Loan ID', 'Member No', 'Member', 'Arrears', 'Overdue installments', 'Oldest unpaid due', 'Days past due', 'Aging bucket', 'Paid as of date', 'Balance as of date', 'As of'] if overdue_only else [
        'Loan ID', 'Member No', 'Member', 'Principal', 'Rate %', 'Months', 'Contract total', 'Paid', 'Contract balance', 'Status'])
    for row in rows:
        writer.writerow([csv_safe(row[k]) for k in keys] + ([as_of.isoformat()] if overdue_only else []))
    return send_file(io.BytesIO(output.getvalue().encode('utf-8-sig')), mimetype='text/csv',
                     as_attachment=True, download_name='coop-delinquent-loans.csv' if overdue_only else 'coop-ledger-report.csv')


@web.get('/pipeline')
@permission_required('run_pipeline')
def pipeline():
    return render_template('pipeline.html')


@web.get('/architecture')
def architecture():
    return send_file(BASE_DIR / 'docs' / 'architecture.html')


@web.get('/compare')
def compare():
    return render_template('compare.html')


@web.get('/health')
def health():
    with connect() as db:
        db.execute('SELECT 1').fetchone()
    return {'status': 'ok'}


@web.get('/favicon.ico')
def favicon():
    return send_file(BASE_DIR / 'loan_app/static/favicon.svg', mimetype='image/svg+xml')
