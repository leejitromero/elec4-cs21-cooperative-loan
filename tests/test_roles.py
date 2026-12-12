"""Role separation must hold at endpoints, in the UI, and across schema upgrades."""
from pathlib import Path
import sqlite3
import tempfile
import unittest
from werkzeug.security import generate_password_hash, check_password_hash
from app import create_app
from loan_app.clock import today
from loan_app.db import connect, migrate_roles
from scripts.seed import seed_staff_samples, OFFICER_NAMES
from tests.support import AppCase
from tests.test_api import NEW_MEMBER, NEW_LOAN


class RoleTests(AppCase):
    def test_bookkeeper_member_officer_payment_flow(self):
        self.login('bookkeeper')
        result = self.mutate('/api/members', NEW_MEMBER)
        self.assertEqual(result.status_code, 201)
        member_id = result.json['id']
        self.assertEqual(self.mutate(f'/api/members/{member_id}/shares', {
            'entry_type': 'contribution', 'amount': 500, 'posted_on': today().isoformat()}).status_code, 201)
        self.login('member', email=NEW_MEMBER['email'], password=NEW_MEMBER['password'])
        response = self.mutate('/api/loan-applications', dict(NEW_LOAN, member_id=member_id))
        self.assertEqual(response.status_code, 201)
        application_id = response.json['id']
        self.login('bookkeeper')
        self.assertEqual(self.mutate(f'/api/loan-applications/{application_id}/review', {'decision': 'approved'}).status_code, 403)
        self.login('loan_officer')
        reviewed = self.mutate(f'/api/loan-applications/{application_id}/review', {'decision': 'approved'})
        self.assertEqual(reviewed.status_code, 200)
        loan_id = reviewed.json['loan_id']
        payment = {'amount': 1000, 'paid_on': '2026-12-09', 'reference': 'ROLE-FLOW-001'}
        self.assertEqual(self.mutate(f'/api/loans/{loan_id}/payments', payment).status_code, 403)
        self.login('bookkeeper')
        self.assertEqual(self.mutate(f'/api/loans/{loan_id}/payments', payment).status_code, 201)
        self.assertEqual(self.client.get(f'/api/loans/{loan_id}').json['balance'], 11000)
        self.login('member', email=NEW_MEMBER['email'], password=NEW_MEMBER['password'])
        self.assertEqual(self.client.get(f'/api/loans/{loan_id}').json['balance'], 11000)
        self.assertEqual(self.client.get(f'/api/members/{member_id}/shares').json['balance'], 500)
        self.assertEqual(self.client.get('/api/loans/1').status_code, 403)

    def test_forbidden_mutations_do_not_change_ledger(self):
        with self.app.app_context(), connect() as db:
            counts = {table: db.execute('SELECT COUNT(*) FROM '+table).fetchone()[0]
                      for table in ('users', 'members', 'loans', 'payments', 'share_entries', 'loan_applications')}
        denied = {
            'bookkeeper': [('/api/loans', 'POST'), ('/api/loans/1', 'PUT'), ('/api/loans/1', 'DELETE'),
                           ('/api/loan-applications/1/review', 'POST'), ('/api/loan-applications', 'POST'), ('/api/staff', 'POST')],
            'loan_officer': [('/api/members', 'POST'), ('/api/members/1', 'PUT'), ('/api/members/1', 'DELETE'),
                             ('/api/members/1/shares', 'POST'), ('/api/loans/1/payments', 'POST'),
                             ('/api/loans/1/checkout', 'POST'), ('/api/loans/1/checkout/refresh', 'POST'),
                             ('/api/loan-applications', 'POST'), ('/api/staff', 'POST')],
            'member': [('/api/members', 'POST'), ('/api/members/1/shares', 'POST'),
                       ('/api/loans/1/payments', 'POST'), ('/api/loan-applications/1/review', 'POST'), ('/api/staff', 'POST')],
        }
        for role, routes in denied.items():
            self.login(role)
            for path, method in routes:
                with self.subTest(role=role, path=path, method=method):
                    self.assertEqual(self.mutate(path, {}, method).status_code, 403)
        with self.app.app_context(), connect() as db:
            self.assertEqual(counts, {t: db.execute('SELECT COUNT(*) FROM '+t).fetchone()[0] for t in counts})

    def test_page_permissions_and_role_labels(self):
        for role, label in [('bookkeeper', 'Bookkeeper'), ('loan_officer', 'Loan Officer')]:
            self.login(role)
            for route in ['/', '/members', '/applications', '/loans', '/loan/1', '/reports', '/share-capital', '/pipeline']:
                response = self.client.get(route)
                self.assertEqual(response.status_code, 200, (role, route))
                self.assertIn(label, response.text)
            self.assertEqual(self.client.get('/staff').status_code, 403)
            self.assertEqual(self.client.get('/api/staff').status_code, 403)
        self.login('loan_officer')
        self.assertNotIn('Post ledger payment', self.client.get('/loan/1').text)
        self.assertNotIn('Register member</a>', self.client.get('/members').text)
        self.assertNotIn('Post share entry', self.client.get('/share-capital').text)
        self.assertEqual(self.client.get('/members/new').status_code, 403)
        self.login('bookkeeper')
        self.assertNotIn('Approve loan</button>', self.client.get('/applications').text)
        self.assertEqual(self.client.get('/loans/new').status_code, 403)

    def test_admin_creates_staff_and_password_is_never_returned(self):
        self.login()
        self.assertEqual(self.client.get('/staff').status_code, 200)
        for role in ('bookkeeper', 'loan_officer', 'admin'):
            data = {'name': 'New Staff '+role, 'email': role+'@staff.test', 'password': 'PrivateStaff123!', 'role': role}
            response = self.mutate('/api/staff', data)
            self.assertEqual(response.status_code, 201)
            self.assertNotIn('password', response.text)
            self.assertEqual(self.mutate('/api/staff', data).status_code, 409)
        for data in [{'role': 'member'}, {'role': 'superadmin'}, {'role': 'bookkeeper', 'name': 'A', 'email': 'wrong', 'password': 'short'}]:
            self.assertEqual(self.mutate('/api/staff', data).status_code, 400)
        self.assertNotIn('password_hash', self.client.get('/api/staff').text)
        self.assertEqual(self.login('bookkeeper', email='bookkeeper@staff.test', password='PrivateStaff123!').status_code, 302)


class RoleMigrationTests(unittest.TestCase):
    def test_invalid_audit_reference_rolls_back_the_schema_upgrade(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'invalid.db'
            db=sqlite3.connect(path)
            try:
                db.executescript('''CREATE TABLE members(id INTEGER PRIMARY KEY);
                    CREATE TABLE users(id INTEGER PRIMARY KEY,email TEXT UNIQUE,name TEXT,password_hash TEXT,
                    role TEXT CHECK(role IN ('admin','member')),member_id INTEGER REFERENCES members(id));
                    INSERT INTO users VALUES(1,'owner@test.local','Owner','retained-hash','admin',NULL);
                    CREATE TABLE audit_reference(user_id INTEGER REFERENCES users(id));
                    INSERT INTO audit_reference VALUES(999);''')
            finally:db.close()
            app=create_app({'TESTING':True,'INITIALIZE_DB':False,'DATABASE':path,'TURSO_DATABASE_URL':'',
                            'TURSO_AUTH_TOKEN':'','APP_ENV':'development','SECRET_KEY':'test-migration'})
            with app.app_context(),self.assertRaisesRegex(RuntimeError,'foreign-key check'):
                migrate_roles()
            with app.app_context(),connect() as db:
                sql=db.execute("SELECT sql FROM sqlite_master WHERE name='users'").fetchone()[0]
                self.assertNotIn('bookkeeper',sql)
                self.assertEqual(db.execute('SELECT password_hash FROM users WHERE id=1').fetchone()[0],'retained-hash')
                self.assertFalse(db.execute("SELECT 1 FROM sqlite_master WHERE name='users_role_upgrade'").fetchone())

    def test_old_schema_preserves_user_hash_and_audit_foreign_keys(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'old.db'
            digest=generate_password_hash('PrivateMigration123!')
            with sqlite3.connect(path) as db:
                db.executescript('''CREATE TABLE members(id INTEGER PRIMARY KEY,member_no TEXT UNIQUE,name TEXT,email TEXT UNIQUE,
                    phone TEXT DEFAULT '',address TEXT DEFAULT '',joined TEXT DEFAULT CURRENT_DATE,status TEXT DEFAULT 'active');
                    CREATE TABLE users(id INTEGER PRIMARY KEY,email TEXT UNIQUE COLLATE NOCASE NOT NULL,name TEXT NOT NULL,
                    password_hash TEXT NOT NULL,role TEXT NOT NULL CHECK(role IN ('admin','member')),
                    member_id INTEGER UNIQUE REFERENCES members(id) ON DELETE CASCADE);
                    CREATE TABLE audit_reference(id INTEGER PRIMARY KEY,user_id INTEGER REFERENCES users(id));''')
                db.execute("INSERT INTO users VALUES(7,'owner@test.local','Original Owner',?,'admin',NULL)",(digest,))
                db.execute('INSERT INTO audit_reference VALUES(1,7)')
            db.close()
            app=create_app({'TESTING':True,'DATABASE':path,'LOAD_SAMPLES':False,'TURSO_DATABASE_URL':'','TURSO_AUTH_TOKEN':'',
                            'APP_ENV':'development','SECRET_KEY':'test-migration-secret-only'})
            with app.app_context(), connect() as db:
                row=db.execute('SELECT * FROM users WHERE id=7').fetchone()
                self.assertEqual(row['password_hash'],digest)
                self.assertTrue(check_password_hash(row['password_hash'],'PrivateMigration123!'))
                self.assertEqual(db.execute('SELECT user_id FROM audit_reference').fetchone()[0],7)
                self.assertFalse(db.execute('PRAGMA foreign_key_check').fetchall())
                for role in ('bookkeeper','loan_officer'):
                    db.execute('INSERT INTO users(email,name,password_hash,role) VALUES(?,?,?,?)',(role+'@test.local',role,digest,role))
            with app.app_context():self.assertFalse(migrate_roles())

    def test_explicit_staff_upgrade_preserves_owner_and_existing_officer_hash(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)
            app=create_app({'TESTING':True,'DATABASE':path/'data.db','LOAD_SAMPLES':False,
                            'CREDENTIALS_FILE':path/'samples.txt','ADMIN_CREDENTIALS_FILE':path/'owner.txt',
                            'TURSO_DATABASE_URL':'','TURSO_AUTH_TOKEN':'','APP_ENV':'development','SECRET_KEY':'unit-test'})
            with app.app_context(),connect() as db:
                owner=dict(db.execute("SELECT * FROM users WHERE role='admin'").fetchone())
                digest=generate_password_hash('RetainedOfficer123!')
                db.execute("INSERT INTO users(email,name,password_hash,role) VALUES(?,?,?,'admin')",
                           ('officer01@coop.example',OFFICER_NAMES[0],digest))
            with app.app_context():
                self.assertTrue(seed_staff_samples(hosted=True))
                self.assertFalse(seed_staff_samples(hosted=True))
                with connect() as db:
                    self.assertEqual(dict(db.execute('SELECT * FROM users WHERE id=?',(owner['id'],)).fetchone()),owner)
                    old=db.execute("SELECT * FROM users WHERE email='officer01@coop.example'").fetchone()
                    self.assertEqual((old['role'],old['password_hash']),('loan_officer',digest))
                    for role in ('bookkeeper','loan_officer','admin'):
                        self.assertGreaterEqual(db.execute('SELECT COUNT(*) FROM users WHERE role=?',(role,)).fetchone()[0],20)
