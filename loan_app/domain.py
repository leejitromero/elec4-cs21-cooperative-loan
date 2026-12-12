"""Shared domain operations used by HTML routes and JSON endpoints."""
from datetime import date
from decimal import Decimal
import re
import uuid
import hashlib
import json

from .calculations import Loan, Ledger, ValidationError, decimal_number, money
from .clock import today


class ConflictError(ValueError):
    """A mutation conflicts with an existing ledger or account."""


def transaction_reference(prefix):
    """The server assigns readable references; historical references stay intact."""
    return f'{prefix}-{today():%Y%m%d}-{uuid.uuid4().hex[:16].upper()}'


def post_once(db, user_id, kind, resource_id, data, post):
    """Replay a successful form submission without posting the money twice.

    Call inside the same immediate transaction as the actual ledger write.
    REST clients may omit submission_id; browser forms always supply one.
    """
    token = data.get('submission_id')
    if 'submission_id' not in data:
        return post()
    try:
        if not isinstance(token, str) or str(uuid.UUID(token)) != token.lower():
            raise ValueError()
        token = token.lower()
        payload = json.dumps({k: v for k, v in data.items() if k != 'submission_id'},
                             sort_keys=True, separators=(',', ':'), allow_nan=False)
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValidationError('Use a valid submission ID and finite JSON values.') from exc
    digest = hashlib.sha256(payload.encode('utf-8')).hexdigest()
    old = db.execute('SELECT * FROM posting_submissions WHERE token=?', (token,)).fetchone()
    if old:
        if (old['user_id'], old['kind'], old['resource_id'], old['payload_hash']) != (user_id, kind, resource_id, digest):
            raise ConflictError('This submission was already posted with different details. Refresh the ledger before posting again.')
        return json.loads(old['result_json'])
    result = post()
    db.execute('''INSERT INTO posting_submissions(token,user_id,kind,resource_id,payload_hash,result_json)
                  VALUES(?,?,?,?,?,?)''', (token, user_id, kind, resource_id, digest, json.dumps(result, allow_nan=False)))
    return result


def loan_activity(loans):
    """Read-only contract-balance movements, ordered by effective date.

    Opening amounts include the scheduled interest already used by Ledger.
    Share capital and pending loan applications are not loan repayments.
    """
    events = []
    for loan in loans:
        reference = f'LN-{loan["id"]:04d}'
        events.append(dict(date=loan['start_date'], kind='loan', label='Loan opened', sign='+',
                           amount=loan['total_repayable'], reference=reference, loan_id=loan['id'],
                           name=loan['name'], member_no=loan['member_no'], source='approved loan',
                           notes=f'Principal {money(loan["principal"]):,.2f} + scheduled interest {money(loan["interest_total"]):,.2f}',
                           order=(loan['start_date'], 0, loan['id'], 0)))
        for payment in loan['payments']:
            events.append(dict(date=payment['paid_on'], kind='payment', label='Payment received', sign='−',
                               amount=payment['amount'], reference=payment['reference'], loan_id=loan['id'],
                               name=loan['name'], member_no=loan['member_no'], source=payment['source'],
                               notes=payment['notes'], order=(payment['paid_on'], 1, loan['id'], payment['id'])))
    balance = Decimal('0')
    events.sort(key=lambda e: e['order'])
    for event in events:
        balance += money(event['amount']) * (1 if event['kind'] == 'loan' else -1)
        event['running_balance'] = float(money(balance))
        del event['order']
    return events


def text_field(data, key, maximum=150, required=True):
    value = data.get(key, '')
    if not isinstance(value, str) or len(value.strip()) > maximum or (required and not value.strip()):
        raise ValidationError(f'{key.replace("_", " ").capitalize()} is required and must be at most {maximum} characters.'
                              if required else f'{key} must be text of at most {maximum} characters.')
    try:
        value.encode('utf-8')
    except UnicodeError as exc:
        raise ValidationError(f'{key} must contain valid Unicode text.') from exc
    return value.strip()


def member_fields(data, require_password=False):
    result = {key: text_field(data, key, maximum, required)
              for key, maximum, required in [('member_no', 24, True), ('name', 100, True),
                                              ('email', 150, True), ('phone', 11, False), ('address', 250, False)]}
    result['email'] = result['email'].lower()
    if result['phone'] and not re.fullmatch(r'[0-9]{11}', result['phone']):
        raise ValidationError('Phone number must contain exactly 11 digits, or be left blank.')
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', result['email']):
        raise ValidationError('Enter a valid email address.')
    if not re.fullmatch(r'[A-Za-z0-9-]{1,24}', result['member_no']):
        raise ValidationError('Member number may contain letters, numbers and hyphens.')
    if require_password:
        password = data.get('password', '')
        if not isinstance(password, str) or not 10 <= len(password) <= 128:
            raise ValidationError('Initial password must be 10 to 128 characters.')
        try:
            password.encode('utf-8')
        except UnicodeError as exc:
            raise ValidationError('Initial password must contain valid Unicode text.') from exc
        result['password'] = password
    return result


def loan_fields(data):
    member_id = decimal_number(data.get('member_id'), 'Member ID')
    if not 0 < member_id <= 2147483647 or member_id != int(member_id):
        raise ValidationError('Choose an active member.')
    loan = Loan(int(member_id), data.get('principal'), data.get('annual_rate'), data.get('term_months'))
    loan.payment()
    start = text_field(data, 'start_date', 10)
    loan.schedule(start)
    if date.fromisoformat(start) > today():
        raise ValidationError('An active loan cannot start in the future.')
    return {'member_id': int(member_id), 'principal': float(loan.principal),
            'annual_rate': float(loan.annual_rate), 'term_months': int(decimal_number(loan.term_months)),
            'purpose': text_field(data, 'purpose', 200), 'start_date': start}


def account(db, loan_id):
    row = db.execute('''SELECT l.*,m.name,m.member_no,m.email FROM loans l
                        JOIN members m ON m.id=l.member_id WHERE l.id=?''', (loan_id,)).fetchone()
    if row is None:
        return None
    payments = [dict(p) for p in db.execute('SELECT * FROM payments WHERE loan_id=? ORDER BY paid_on,id', (loan_id,))]
    schedule = Loan(row['member_id'], row['principal'], row['annual_rate'], row['term_months']).schedule(row['start_date'])
    ledger = Ledger(schedule, payments)
    result = dict(row, payments=payments, schedule=schedule, paid=float(ledger.paid),
                total_repayable=float(ledger.total), balance=float(ledger.balance),
                interest_total=float(money(ledger.total-money(row['principal']))),
                monthly_payment=float(Loan(0, row['principal'], row['annual_rate'], row['term_months']).payment()),
                next_payment=float(ledger.next_payment()),
                progress=min(100, round(float(ledger.paid/ledger.total)*100, 1)))
    result['activity'] = loan_activity([result])
    return result


def portfolio(db, member_id=None):
    query = 'SELECT id FROM loans' + (' WHERE member_id=?' if member_id is not None else '') + ' ORDER BY id DESC'
    return [account(db, r['id']) for r in db.execute(query, (member_id,) if member_id is not None else ())]


def uncollected_schedule(loan):
    """Project unpaid scheduled amounts, allocating recorded credits oldest first.

    Within an installment, interest is credited first. This projection does not
    rewrite the contractual schedule or create principal-accounting entries.
    """
    credit = money(loan['paid'])
    result = []
    for row in loan['schedule']:
        consumed = min(credit, money(row['payment']))
        interest_credit = min(consumed, money(row['interest']))
        principal_credit = consumed - interest_credit
        credit -= consumed
        result.append(dict(row, interest=float(money(row['interest'])-interest_credit),
                           principal=float(money(row['principal'])-principal_credit),
                           payment=float(money(row['payment'])-consumed)))
    return result


def record_payment(db, loan_id, data, source='manual'):
    loan = account(db, loan_id)
    if loan is None:
        raise ValidationError('Loan not found.')
    amount = decimal_number(data.get('amount'), 'Payment')
    if amount <= 0 or amount != money(amount):
        raise ValidationError('Payment must be positive with at most two decimals.')
    if amount > money(loan['balance']):
        raise ValidationError('Payment exceeds the remaining contractual balance.')
    if db.execute("SELECT 1 FROM payment_requests WHERE loan_id=? AND status='ACTIVE'", (loan_id,)).fetchone() and source == 'manual':
        raise ConflictError('A test checkout is pending. Wait for its verified completion or expiry before recording another payment.')
    paid_on = text_field(data, 'paid_on', 10)
    try:
        day = date.fromisoformat(paid_on)
        if day.isoformat() != paid_on or day < date.fromisoformat(loan['start_date']) or day > today():
            raise ValueError()
    except ValueError as exc:
        raise ValidationError('Payment date must be from the loan start date through today.') from exc
    reference = (transaction_reference('PAY') if source == 'manual'
                 else text_field(data, 'reference', 100))
    notes = text_field(data, 'notes', 250, False)
    cursor = db.execute('INSERT INTO payments(loan_id,amount,paid_on,reference,notes,source) VALUES(?,?,?,?,?,?)',
                        (loan_id, float(amount), paid_on, reference, notes, source))
    db.execute('UPDATE loans SET status=? WHERE id=?',
               ('paid' if money(loan['balance']) == amount else 'active', loan_id))
    return dict(id=cursor.lastrowid, loan_id=loan_id, amount=float(amount), reference=reference, paid_on=paid_on)


def share_ledger(db, member_id):
    """Share capital is equity and remains separate from loan payments."""
    member = db.execute('SELECT * FROM members WHERE id=?', (member_id,)).fetchone()
    if member is None:
        return None
    balance = Decimal('0')
    contributions = Decimal('0')
    withdrawals = Decimal('0')
    entries = []
    for row in db.execute('SELECT * FROM share_entries WHERE member_id=? ORDER BY posted_on,id', (member_id,)):
        amount = money(row['amount'])
        if row['entry_type'] == 'contribution':
            balance += amount
            contributions += amount
        else:
            balance -= amount
            withdrawals += amount
        entries.append(dict(row, running_balance=float(money(balance))))
    return dict(member=dict(member), entries=entries, balance=float(money(balance)),
                contributions=float(money(contributions)), withdrawals=float(money(withdrawals)))


def record_share(db, member_id, data, officer_id):
    ledger = share_ledger(db, member_id)
    if ledger is None:
        raise ValidationError('Member not found.')
    amount = decimal_number(data.get('amount'), 'Share amount')
    if not 0 < amount <= 100_000_000 or amount != money(amount):
        raise ValidationError('Share amount must be positive, at most PHP 100,000,000, and have at most two decimals.')
    kind = text_field(data, 'entry_type', 20)
    if kind not in {'contribution', 'withdrawal'}:
        raise ValidationError('Choose a contribution or withdrawal.')
    posted_on = text_field(data, 'posted_on', 10)
    try:
        day = date.fromisoformat(posted_on)
        if day.isoformat() != posted_on or day < date.fromisoformat(ledger['member']['joined']) or day > today():
            raise ValueError()
    except ValueError as exc:
        raise ValidationError('Share entry date must be from the member joining date through today.') from exc
    candidate = dict(entry_type=kind, amount=float(amount), posted_on=posted_on, id=2**63-1)
    balance = Decimal('0')
    for entry in sorted([*ledger['entries'], candidate], key=lambda row: (row['posted_on'], row['id'])):
        balance += money(entry['amount']) * (1 if entry['entry_type'] == 'contribution' else -1)
        if balance < 0:
            raise ConflictError('Withdrawal would make the share capital negative on its posting date or a later ledger date.')
    reference = transaction_reference('SH')
    db.execute('''INSERT INTO share_entries(member_id,entry_type,amount,posted_on,reference,notes,recorded_by)
                  VALUES(?,?,?,?,?,?,?)''',
               (member_id, kind, float(amount), posted_on, reference, text_field(data, 'notes', 250, False), officer_id))
    return share_ledger(db, member_id)


def submit_application(db, data, user_id):
    fields = loan_fields(data)
    if not db.execute("SELECT 1 FROM members WHERE id=? AND status='active'", (fields['member_id'],)).fetchone():
        raise ValidationError('Choose an existing active member.')
    cursor = db.execute('''INSERT INTO loan_applications(member_id,principal,annual_rate,term_months,purpose,start_date,submitted_by)
                           VALUES(:member_id,:principal,:annual_rate,:term_months,:purpose,:start_date,:submitted_by)''',
                        dict(fields, submitted_by=user_id))
    return cursor.lastrowid


def review_application(db, application_id, data, officer_id):
    """Only a pending request can be reviewed; approval creates exactly one loan."""
    row = db.execute('SELECT * FROM loan_applications WHERE id=?', (application_id,)).fetchone()
    if row is None:
        raise ValidationError('Loan application not found.')
    if row['status'] != 'pending':
        raise ConflictError('This application has already been reviewed. No additional loan was created.')
    decision = text_field(data, 'decision', 20)
    if decision not in {'approved', 'rejected'}:
        raise ValidationError('Choose approved or rejected.')
    note = text_field(data, 'decision_note', 250, required=decision == 'rejected')
    loan_id = None
    if decision == 'approved':
        fields = {key: row[key] for key in ('member_id', 'principal', 'annual_rate', 'term_months', 'purpose', 'start_date')}
        for key in ('annual_rate', 'term_months', 'start_date'):
            if key in data:
                fields[key] = data[key]
        fields = loan_fields(fields)
        if not db.execute("SELECT 1 FROM members WHERE id=? AND status='active'", (fields['member_id'],)).fetchone():
            raise ValidationError('Only an active member can receive a loan.')
        cursor = db.execute('''INSERT INTO loans(member_id,principal,annual_rate,term_months,purpose,start_date)
                               VALUES(:member_id,:principal,:annual_rate,:term_months,:purpose,:start_date)''', fields)
        loan_id = cursor.lastrowid
    db.execute('''UPDATE loan_applications SET status=?,reviewed_by=?,decision_note=?,
                  reviewed_at=CURRENT_TIMESTAMP,loan_id=? WHERE id=?''',
               (decision, officer_id, note, loan_id, application_id))
    return dict(id=application_id, status=decision, loan_id=loan_id)


def application_list(db, member_id=None):
    where = ' WHERE a.member_id=?' if member_id is not None else ''
    return [dict(row) for row in db.execute('''SELECT a.*,m.name,m.member_no FROM loan_applications a
                                              JOIN members m ON m.id=a.member_id'''
                                          + where + ' ORDER BY a.id DESC', (member_id,) if member_id is not None else ())]


def report_date(value=None):
    if value is None:
        return today()
    try:
        result = date.fromisoformat(value)
        if result.isoformat() != value or result > today():
            raise ValueError()
        return result
    except (TypeError, ValueError) as exc:
        raise ValidationError('Report date must be YYYY-MM-DD and cannot be in the future.') from exc


def delinquency(loan, as_of):
    """Credits dated by the cutoff pay the oldest installment first; no fees/grace period."""
    paid = sum((money(p['amount']) for p in loan['payments'] if p['paid_on'] <= as_of.isoformat()), Decimal('0'))
    credit = paid
    overdue = []
    for installment in loan['schedule']:
        applied = min(credit, money(installment['payment']))
        credit -= applied
        remaining = money(installment['payment']) - applied
        if installment['due_date'] < as_of.isoformat() and remaining > 0:
            overdue.append(dict(installment, unpaid=float(remaining)))
    days = (as_of - date.fromisoformat(overdue[0]['due_date'])).days if overdue else 0
    if days == 0:
        bucket = 'Current'
    elif days <= 30:
        bucket = '1–30'
    elif days <= 60:
        bucket = '31–60'
    elif days <= 90:
        bucket = '61–90'
    else:
        bucket = '91+'
    return dict(arrears=float(money(sum((money(row['unpaid']) for row in overdue), Decimal('0')))),
                overdue_installments=len(overdue), oldest_due_date=overdue[0]['due_date'] if overdue else None,
                days_past_due=days, aging_bucket=bucket, paid_as_of=float(money(paid)),
                balance_as_of=float(money(loan['total_repayable']) - paid))


def delinquent_report(db, as_of):
    rows = [dict(loan, **delinquency(loan, as_of)) for loan in portfolio(db)]
    rows = sorted((row for row in rows if row['arrears'] > 0), key=lambda row: (-row['days_past_due'], row['id']))
    return dict(as_of=as_of.isoformat(), data=rows,
                summary=dict(loans=len(rows), arrears=round(sum(row['arrears'] for row in rows), 2),
                             oldest_days=max((row['days_past_due'] for row in rows), default=0)))
