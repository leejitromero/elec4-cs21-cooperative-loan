"""Initialize a clean workspace; prepare optional presentation fixtures separately."""
from pathlib import Path
import argparse
import csv
import io
import secrets
from flask import current_app
from werkzeug.security import generate_password_hash
from config import BASE_DIR
from loan_app.db import connect

# Fictional full names for presentation records; unrelated to actual borrowers.
MEMBER_NAMES = (
    'Adrian Miguel Santos', 'Bea Nicole Dela Cruz', 'Carlo James Mendoza',
    'Danica Mae Reyes', 'Emmanuel Luis Garcia', 'Faith Angela Ramos',
    'Gabriel Anton Flores', 'Hannah Sofia Torres', 'Ivan Joshua Bautista',
    'Julia Camille Aquino', 'Kevin Rafael Castillo', 'Lara Isabel Navarro',
    'Marco Daniel Villanueva', 'Nina Patricia Mercado', 'Oliver Francis Santiago',
    'Patricia Anne Gonzales', 'Rafael Vincent Lim', 'Samantha Rose Diaz',
    'Tristan Paolo Rivera', 'Vanessa Marie Cruz',
)
OFFICER_NAMES = (
    'Alberto Ramon Delgado', 'Bernadette Claire Soriano', 'Christian Noel Valencia',
    'Diana Louise Fernandez', 'Eduardo Martin Salazar', 'Frances Elaine Gutierrez',
    'Gerald Patrick Robles', 'Helena Grace Tan', 'Isaac Benedict Perez',
    'Joanna Christine Manalo', 'Kenneth Angelo Pascual', 'Lorraine Michelle David',
    'Michael Lawrence Medina', 'Natalie Andrea Francisco', 'Oscar Dominic Velasco',
    'Pauline Theresa Agustin', 'Ricardo Jerome Pineda', 'Stephanie Joy Serrano',
    'Timothy Allan Caballero', 'Veronica Elise Espinosa',
)
PURPOSES = ('Small business', 'Education', 'Home improvement', 'Farm supplies', 'Emergency fund')


def sample_credentials():
    """Generated locally and ignored by Git; no reusable passwords in source."""
    path = Path(current_app.config.get('CREDENTIALS_FILE', Path(current_app.config['DATABASE']).parent / 'presentation-credentials.txt'))
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(secrets.token_urlsafe(12) + '\n' + secrets.token_urlsafe(12) + '\n', encoding='utf-8')
    admin, member = path.read_text(encoding='utf-8').splitlines()[:2]
    return {'admin': admin, 'member': member}


def seed_capital_and_applications():
    """One-time additive fixtures for the original fictional seeded members only."""
    from loan_app.clock import today
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute("SELECT 1 FROM app_migrations WHERE name='cs21-capital-applications'").fetchone():
            return
        for member in db.execute('SELECT id,member_no,email FROM members').fetchall():
            number = member['id']
            if member['member_no'] != f'M-{number:04d}' or member['email'] != f'member{number}@coop.demo' or not 1 <= number <= 20:
                continue
            db.execute("INSERT INTO share_entries(member_id,entry_type,amount,posted_on,reference,notes) VALUES(?,'contribution',?,?,?,?)",
                       (number, 1000 + number * 100, today().isoformat(), f'SHARE-DEMO-{number:04d}', 'Fictional opening share capital'))
        db.execute("""INSERT INTO loan_applications(member_id,principal,annual_rate,term_months,purpose,start_date,status,loan_id,decision_note,reviewed_at)
                      SELECT member_id,principal,annual_rate,term_months,purpose,start_date,'approved',id,
                             'Existing demonstration loan carried forward during schema upgrade.',CURRENT_TIMESTAMP FROM loans""")
        db.execute("INSERT INTO app_migrations(name) VALUES('cs21-capital-applications')")


def seed_samples():
    """Idempotent fixture load; deleted records stay deleted on app restart."""
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM users LIMIT 1').fetchone():
            return
        credentials = sample_credentials()
        hashes = {role: generate_password_hash(password) for role, password in credentials.items()}
        for i, name in enumerate(MEMBER_NAMES, 1):
            email = f'member{i}@coop.demo'
            db.execute('INSERT INTO members(id,member_no,name,email,phone,address) VALUES(?,?,?,?,?,?)',
                       (i, f'M-{i:04d}', name, email, f'0900000{i:04d}', f'Fictional Zone {(i-1)%5+1}, Demo Town'))
            db.execute('INSERT INTO users(email,name,password_hash,role,member_id) VALUES(?,?,?,?,?)',
                       (email, name, hashes['member'], 'member', i))
            db.execute('INSERT INTO users(email,name,password_hash,role) VALUES(?,?,?,?)',
                       ('admin@coop.demo' if i == 1 else f'admin{i}@coop.demo', OFFICER_NAMES[i-1], hashes['admin'], 'admin'))
            db.execute('INSERT INTO loans(id,member_id,principal,annual_rate,term_months,purpose,start_date) VALUES(?,?,?,?,?,?,?)',
                       (i, i, 10000+i*2500, 6+i%5*1.5, 12+i%3*6, PURPOSES[(i-1)%5], '2026-10-01'))
            db.execute('INSERT INTO payments(loan_id,amount,paid_on,reference,notes,source) VALUES(?,?,?,?,?,?)',
                       (i, 500+i*25, '2026-11-01', f'DEMO-{i:04d}', 'Fictional opening ledger entry', 'seed'))
            db.execute('INSERT INTO payment_requests(loan_id,provider_id,reference,amount,status) VALUES(?,?,?,?,?)',
                       (i, f'SIMULATED-{i:04d}', f'SEED-REQUEST-{i:04d}', 500+i*25, 'SIMULATED'))
    from pipeline.run import execute_pipeline
    for i in range(20):
        execute_pipeline((BASE_DIR / 'data' / 'raw' / 'loans.csv').read_text(encoding='utf-8'),
                         source=f'seed verification {i+1:02d}')


def seed_hosted_samples():
    """Add an explicit presentation dataset without replacing existing accounts/history.

    Separate checkpoints make an interrupted pipeline phase resumable. Completed
    datasets are never refilled on restart or on a repeated invocation.
    """
    from loan_app.calculations import Loan, add_months, money
    from loan_app.clock import today
    from pipeline.acquire import AcquireStage
    from pipeline.validate import ValidateStage
    from pipeline.clean import CleanStage
    from pipeline.run import execute_pipeline

    marker = 'hosted-presentation-v1'
    records_marker = marker + '-records'
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute('SELECT 1 FROM app_migrations WHERE name=?', (marker,)).fetchone():
            return False
        if not db.execute('SELECT 1 FROM app_migrations WHERE name=?', (records_marker,)).fetchone():
            officer = db.execute("SELECT id FROM users WHERE role='admin' ORDER BY id LIMIT 1").fetchone()
            if officer is None:
                raise ValueError('Initialize the owner administrator before adding presentation records.')
            credentials = sample_credentials()
            hashes = {role: generate_password_hash(password) for role, password in credentials.items()}
            start = add_months(today().replace(day=1), -2)
            payment_date = add_months(today().replace(day=1), -1)
            for i, name in enumerate(MEMBER_NAMES, 1):
                member_no = f'SAMPLE-{i:04d}'
                email = f'member{i:02d}@coop.example'
                admin_email = f'officer{i:02d}@coop.example'
                if (db.execute('SELECT 1 FROM members WHERE member_no=? OR email=?', (member_no, email)).fetchone()
                        or db.execute('SELECT 1 FROM users WHERE email IN (?,?)', (email, admin_email)).fetchone()):
                    raise ValueError('A reserved sample identifier already exists. No existing record was replaced.')
                cursor = db.execute('''INSERT INTO members(member_no,name,email,phone,address,joined)
                                       VALUES(?,?,?,?,?,?)''',
                                    (member_no, name, email,
                                     f'0900000{i:04d}', f'Fictional Zone {(i-1)%5+1}, Sample Town', start))
                member_id = cursor.lastrowid
                db.execute('INSERT INTO users(email,name,password_hash,role,member_id) VALUES(?,?,?,?,?)',
                           (email, name, hashes['member'], 'member', member_id))
                db.execute("INSERT INTO users(email,name,password_hash,role) VALUES(?,?,?,'admin')",
                           (admin_email, OFFICER_NAMES[i-1], hashes['admin']))
                principal, annual, term = 10000+i*2500, 6+i%5*1.5, 12+i%3*6
                schedule = Loan(member_id, principal, annual, term).schedule(start)
                total = money(sum(money(row['payment']) for row in schedule))
                amount = total if i % 5 == 0 else money(schedule[0]['payment']) / (2 if i % 3 == 0 else 1)
                amount = money(amount)
                cursor = db.execute('''INSERT INTO loans(member_id,principal,annual_rate,term_months,purpose,status,start_date)
                                       VALUES(?,?,?,?,?,?,?)''',
                                    (member_id, principal, annual, term, PURPOSES[(i-1) % len(PURPOSES)],
                                     'paid' if amount == total else 'active', start))
                loan_id = cursor.lastrowid
                db.execute('''INSERT INTO loan_applications
                              (member_id,principal,annual_rate,term_months,purpose,start_date,status,
                               submitted_by,reviewed_by,decision_note,reviewed_at,loan_id)
                              VALUES(?,?,?,?,?,?,'approved',?,?,?,CURRENT_TIMESTAMP,?)''',
                           (member_id, principal, annual, term, PURPOSES[(i-1) % len(PURPOSES)], start,
                            officer['id'], officer['id'], 'Fictional opening loan for presentation.', loan_id))
                db.execute('''INSERT INTO share_entries
                              (member_id,entry_type,amount,posted_on,reference,notes,recorded_by)
                              VALUES(?,'contribution',?,?,?,?,?)''',
                           (member_id, 1000+i*100, start, f'SAMPLE-SHARE-{i:04d}',
                            'Fictional opening share capital.', officer['id']))
                db.execute('INSERT INTO payments(loan_id,amount,paid_on,reference,notes,source) VALUES(?,?,?,?,?,?)',
                           (loan_id, float(amount), payment_date, f'SAMPLE-PAY-{i:04d}',
                            'Fictional opening payment; no real money collected.', 'seed'))
                db.execute('INSERT INTO payment_requests(loan_id,provider_id,reference,amount,status) VALUES(?,?,?,?,?)',
                           (loan_id, f'SIMULATED-SAMPLE-{i:04d}', f'SAMPLE-REQUEST-{i:04d}', float(amount), 'SIMULATED'))
                if i <= 5:
                    db.execute('''INSERT INTO loan_applications
                                  (member_id,principal,annual_rate,term_months,purpose,start_date,status,submitted_by)
                                  VALUES(?,?,?,?,?,?,'pending',?)''',
                               (member_id, 5000+i*1000, 6, 12, 'Additional working capital', today().isoformat(), officer['id']))
                if i <= 2:
                    db.execute('''INSERT INTO loan_applications
                                  (member_id,principal,annual_rate,term_months,purpose,start_date,status,
                                   submitted_by,reviewed_by,decision_note,reviewed_at)
                                  VALUES(?,?,?,?,?,?,'rejected',?,?,?,CURRENT_TIMESTAMP)''',
                               (member_id, 3000, 6, 6, 'Equipment purchase', today().isoformat(),
                                officer['id'], officer['id'], 'Incomplete supporting information.'))
            db.execute('INSERT INTO app_migrations(name) VALUES(?)', (records_marker,))

    content = (BASE_DIR / 'data/raw/loans.csv').read_text(encoding='utf-8')
    valid = ValidateStage().run(AcquireStage().run(content))['records']
    rows = CleanStage().run(valid)
    # Twenty real small pipeline executions, rather than copied/fabricated logs.
    for index, row in enumerate(rows, 1):
        source = f'presentation record {index:02d}'
        with connect() as db:
            if db.execute('SELECT 1 FROM pipeline_runs WHERE source=?', (source,)).fetchone():
                continue
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=('source_id', 'principal', 'annual_rate', 'term_months'))
        writer.writeheader()
        writer.writerow({key: row[key] for key in writer.fieldnames})
        result = execute_pipeline(output.getvalue(), source=source)
        if result['status'] != 'done':
            raise ValueError('A presentation pipeline run failed. Inspect its saved log before retrying.')
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('INSERT INTO app_migrations(name) VALUES(?)', (marker,))
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group()
    options.add_argument('--samples', action='store_true', help='Prepare a separate local presentation database; normal data is unchanged.')
    options.add_argument('--hosted-samples', action='store_true', help='Explicitly add fictional presentation records to the configured remote database, preserving existing accounts/history.')
    args = parser.parse_args()
    from app import create_app
    settings = {}
    if args.samples:
        settings = {'DATABASE': BASE_DIR / 'instance/presentation.db', 'LOAD_SAMPLES': True,
                    'TURSO_DATABASE_URL': '', 'TURSO_AUTH_TOKEN': '',
                    'CREDENTIALS_FILE': BASE_DIR / 'instance/presentation-credentials.txt'}
    app = create_app(settings)
    if args.hosted_samples:
        if not app.config.get('TURSO_DATABASE_URL'):
            raise SystemExit('--hosted-samples requires an explicitly configured remote database.')
        app.config['CREDENTIALS_FILE'] = BASE_DIR / 'instance/hosted-sample-credentials.txt'
        with app.app_context():
            seed_hosted_samples()
    with app.app_context(), connect() as db:
        for table in ('users', 'members', 'share_entries', 'loan_applications', 'loans', 'payments',
                      'payment_requests', 'pipeline_records', 'pipeline_runs'):
            print(f'{table}: {db.execute("SELECT COUNT(*) FROM " + table).fetchone()[0]}')
    if args.hosted_samples:
        print('Hosted presentation records added once; existing accounts and history preserved.')
        print('Generated sample passwords: instance/hosted-sample-credentials.txt; keep private.')
    elif args.samples:
        print('Presentation data: instance/presentation.db; normal workspace was not replaced.')
        print('To present it, set DATABASE_PATH to that file before starting app.py.')
        print('Sample passwords: instance/presentation-credentials.txt (first officer, second member).')
    else:
        print('Clean workspace initialized. Admin account: instance/admin-credentials.txt, or your configured hosting credentials.')


if __name__ == '__main__':
    main()
