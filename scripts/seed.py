"""Initialize a clean workspace; prepare optional presentation fixtures separately."""
from pathlib import Path
import argparse
import secrets
from flask import current_app
from werkzeug.security import generate_password_hash
from config import BASE_DIR
from loan_app.db import connect

FIRST_NAMES = ('Amara', 'Basil', 'Celia', 'Dante', 'Elena', 'Felix', 'Gia', 'Hugo', 'Isla', 'Jules',
               'Kira', 'Leo', 'Mina', 'Nico', 'Orla', 'Paolo', 'Quinn', 'Rosa', 'Santi', 'Tala')
LAST_NAMES = ('Rivera', 'Solis', 'Mendoza', 'Cruz', 'Reyes')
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
        for i, first in enumerate(FIRST_NAMES, 1):
            name = f'{first} {LAST_NAMES[(i-1) % len(LAST_NAMES)]}'
            email = f'member{i}@coop.demo'
            db.execute('INSERT INTO members(id,member_no,name,email,phone,address) VALUES(?,?,?,?,?,?)',
                       (i, f'M-{i:04d}', name, email, f'0900000{i:04d}', f'Fictional Zone {(i-1)%5+1}, Demo Town'))
            db.execute('INSERT INTO users(email,name,password_hash,role,member_id) VALUES(?,?,?,?,?)',
                       (email, name, hashes['member'], 'member', i))
            db.execute('INSERT INTO users(email,name,password_hash,role) VALUES(?,?,?,?)',
                       ('admin@coop.demo' if i == 1 else f'admin{i}@coop.demo', f'Demo Officer {i:02d}', hashes['admin'], 'admin'))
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


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--samples', action='store_true', help='Prepare a separate presentation database; normal data is unchanged.')
    args = parser.parse_args()
    from app import create_app
    settings = {}
    if args.samples:
        settings = {'DATABASE': BASE_DIR / 'instance/presentation.db', 'LOAD_SAMPLES': True,
                    'TURSO_DATABASE_URL': '', 'TURSO_AUTH_TOKEN': '',
                    'CREDENTIALS_FILE': BASE_DIR / 'instance/presentation-credentials.txt'}
    app = create_app(settings)
    with app.app_context(), connect() as db:
        for table in ('users', 'members', 'share_entries', 'loan_applications', 'loans', 'payments',
                      'payment_requests', 'pipeline_records', 'pipeline_runs'):
            print(f'{table}: {db.execute("SELECT COUNT(*) FROM " + table).fetchone()[0]}')
    if args.samples:
        print('Presentation data: instance/presentation.db; normal workspace was not replaced.')
        print('To present it, set DATABASE_PATH to that file before starting app.py.')
        print('Sample passwords: instance/presentation-credentials.txt (first officer, second member).')
    else:
        print('Clean workspace initialized. Admin account: instance/admin-credentials.txt, or your configured hosting credentials.')


if __name__ == '__main__':
    main()
