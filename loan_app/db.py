"""SQLite transactions, schema and a single administrator account."""
from contextlib import contextmanager
from pathlib import Path
import json
import secrets
import sqlite3
import requests
import turso_serverless
from turso_serverless.session import Session as TursoSession

from flask import current_app
from werkzeug.security import generate_password_hash
from config import BASE_DIR, DB_PATH


class DatabaseUnavailableError(Exception):
    """The configured remote database cannot be reached safely."""


class BoundedTursoSession(TursoSession):
    """Keep the pinned driver's HTTP transport bounded, without retrying writes."""

    def _post(self, path, body):
        try:
            response = requests.post(self._base_url + path,
                                     data=json.dumps(body, allow_nan=False).encode('utf-8'),
                                     headers=self._headers(), timeout=10, allow_redirects=False)
            if response.status_code != 200:
                raise requests.RequestException('Remote database request failed.')
            return response.content
        except requests.RequestException as exc:
            self._reset_stream()
            raise DatabaseUnavailableError('Database unavailable. Refresh to check the ledger before retrying a submission.') from exc


def _finish(connection, operation, remote):
    """A failed remote cleanup must not mask a validated domain error or confirmed commit."""
    try:
        getattr(connection, operation)()
    except Exception:
        if not remote:
            raise
        current_app.logger.warning('Remote database connection cleanup failed; no write was retried.')


@contextmanager
def connect():
    remote_url = current_app.config.get('TURSO_DATABASE_URL')
    if remote_url:
        connection = turso_serverless.Connection(BoundedTursoSession(remote_url, auth_token=current_app.config['TURSO_AUTH_TOKEN']))
        connection.row_factory = turso_serverless.Row
    else:
        path = Path(current_app.config.get('DATABASE', DB_PATH))
        path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(path, timeout=15)
        connection.row_factory = sqlite3.Row
    try:
        connection.execute('PRAGMA foreign_keys = ON')
        yield connection
        connection.commit()
    except turso_serverless.IntegrityError as exc:
        _finish(connection, 'rollback', bool(remote_url))
        raise sqlite3.IntegrityError('Duplicate or protected ledger record.') from exc
    except turso_serverless.DatabaseError as exc:
        _finish(connection, 'rollback', bool(remote_url))
        raise DatabaseUnavailableError('Database operation failed. Refresh to check your records before retrying.') from exc
    except Exception:
        _finish(connection, 'rollback', bool(remote_url))
        raise
    finally:
        _finish(connection, 'close', bool(remote_url))


def init_db():
    with connect() as db:
        if not current_app.config.get('TURSO_DATABASE_URL'):
            db.execute('PRAGMA journal_mode = WAL')
        db.executescript('''
        CREATE TABLE IF NOT EXISTS members (
          id INTEGER PRIMARY KEY, member_no TEXT NOT NULL UNIQUE,
          name TEXT NOT NULL, email TEXT NOT NULL UNIQUE COLLATE NOCASE,
          phone TEXT NOT NULL DEFAULT '', address TEXT NOT NULL DEFAULT '',
          joined TEXT NOT NULL DEFAULT CURRENT_DATE, status TEXT NOT NULL DEFAULT 'active');
        CREATE TABLE IF NOT EXISTS users (
          id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE COLLATE NOCASE,
          name TEXT NOT NULL, password_hash TEXT NOT NULL,
          role TEXT NOT NULL CHECK(role IN ('admin','bookkeeper','loan_officer','member')),
          member_id INTEGER UNIQUE REFERENCES members(id) ON DELETE CASCADE);
        CREATE TABLE IF NOT EXISTS loans (
          id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL REFERENCES members(id),
          principal REAL NOT NULL CHECK(principal>0), annual_rate REAL NOT NULL CHECK(annual_rate>=0),
          term_months INTEGER NOT NULL CHECK(term_months BETWEEN 1 AND 360),
          purpose TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'active',
          start_date TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS payments (
          id INTEGER PRIMARY KEY, loan_id INTEGER NOT NULL REFERENCES loans(id),
          amount REAL NOT NULL CHECK(amount>0), paid_on TEXT NOT NULL,
          reference TEXT NOT NULL UNIQUE, notes TEXT NOT NULL DEFAULT '',
          source TEXT NOT NULL DEFAULT 'manual');
        CREATE TABLE IF NOT EXISTS payment_requests (
          id INTEGER PRIMARY KEY, loan_id INTEGER NOT NULL REFERENCES loans(id),
          provider_id TEXT NOT NULL UNIQUE, reference TEXT NOT NULL UNIQUE,
          amount REAL NOT NULL, status TEXT NOT NULL, checkout_url TEXT NOT NULL DEFAULT '',
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS pipeline_runs (
          id INTEGER PRIMARY KEY, source TEXT NOT NULL, result_json TEXT NOT NULL,
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS pipeline_records (
          source_id TEXT PRIMARY KEY, principal REAL NOT NULL, annual_rate REAL NOT NULL,
          term_months INTEGER NOT NULL, monthly_payment REAL NOT NULL, total_repayable REAL NOT NULL,
          processed_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE TABLE IF NOT EXISTS share_entries (
          id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL REFERENCES members(id),
          entry_type TEXT NOT NULL CHECK(entry_type IN ('contribution','withdrawal')),
          amount REAL NOT NULL CHECK(amount>0), posted_on TEXT NOT NULL,
          reference TEXT NOT NULL UNIQUE, notes TEXT NOT NULL DEFAULT '',
          recorded_by INTEGER REFERENCES users(id));
        CREATE TABLE IF NOT EXISTS loan_applications (
          id INTEGER PRIMARY KEY, member_id INTEGER NOT NULL REFERENCES members(id),
          principal REAL NOT NULL CHECK(principal>0), annual_rate REAL NOT NULL CHECK(annual_rate>=0),
          term_months INTEGER NOT NULL CHECK(term_months BETWEEN 1 AND 360),
          purpose TEXT NOT NULL, start_date TEXT NOT NULL,
          status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
          submitted_by INTEGER REFERENCES users(id), reviewed_by INTEGER REFERENCES users(id),
          decision_note TEXT NOT NULL DEFAULT '', submitted_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
          reviewed_at TEXT, loan_id INTEGER UNIQUE REFERENCES loans(id) ON DELETE SET NULL);
        CREATE TABLE IF NOT EXISTS app_migrations (name TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS posting_submissions (
          token TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id),
          kind TEXT NOT NULL CHECK(kind IN ('payment','share')), resource_id INTEGER NOT NULL,
          payload_hash TEXT NOT NULL, result_json TEXT NOT NULL,
          created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP);
        CREATE INDEX IF NOT EXISTS shares_member ON share_entries(member_id);
        CREATE INDEX IF NOT EXISTS applications_member ON loan_applications(member_id);
        CREATE INDEX IF NOT EXISTS payments_loan ON payments(loan_id);
        CREATE INDEX IF NOT EXISTS loans_member ON loans(member_id);
        ''')
    # Existing hosted schemas are upgraded only by an explicit maintenance step.
    if not current_app.config.get('TURSO_DATABASE_URL'):
        migrate_roles()


def migrate_roles():
    """Upgrade the old role constraint, preserving IDs, hashes and audit references.

    SQLite's documented create/copy/drop/rename procedure runs in one transaction.
    Foreign keys are disabled only on this migration connection, then checked.
    No users are reclassified automatically; explicit sample loading handles that.
    """
    with connect() as db:
        sql = db.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='users'").fetchone()[0]
        if 'bookkeeper' in sql and 'loan_officer' in sql:
            return False
        db.execute('PRAGMA foreign_keys = OFF')
        if db.execute('PRAGMA foreign_keys').fetchone()[0] != 0:
            raise RuntimeError('Role migration requires foreign keys disabled before its transaction.')
        db.execute('BEGIN IMMEDIATE')
        db.execute('''CREATE TABLE users_role_upgrade (
          id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE COLLATE NOCASE,
          name TEXT NOT NULL, password_hash TEXT NOT NULL,
          role TEXT NOT NULL CHECK(role IN ('admin','bookkeeper','loan_officer','member')),
          member_id INTEGER UNIQUE REFERENCES members(id) ON DELETE CASCADE)''')
        db.execute('INSERT INTO users_role_upgrade SELECT id,email,name,password_hash,role,member_id FROM users')
        db.execute('DROP TABLE users')
        db.execute('ALTER TABLE users_role_upgrade RENAME TO users')
        if db.execute('PRAGMA foreign_key_check').fetchall():
            raise RuntimeError('Role migration failed its foreign-key check; transaction rolled back.')
        db.commit()
        db.execute('PRAGMA foreign_keys = ON')
        return True


def admin_credentials():
    """Read the local account file or explicit hosting credentials; never publish them."""
    email = current_app.config.get('ADMIN_EMAIL', 'admin@coop.local')
    password = current_app.config.get('ADMIN_PASSWORD', '')
    if password:
        return {'email': email, 'password': password}
    path = Path(current_app.config.get('ADMIN_CREDENTIALS_FILE',
                                      Path(current_app.config['DATABASE']).parent / 'admin-credentials.txt'))
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(email + '\n' + 'Coop!' + secrets.token_urlsafe(12) + '\n', encoding='utf-8')
    email, password = path.read_text(encoding='utf-8').splitlines()[:2]
    return {'email': email, 'password': password}


def ensure_admin():
    """A fresh normal workspace starts with one admin and no member/loan records."""
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        if db.execute("SELECT 1 FROM users WHERE role='admin'").fetchone():
            return
        credentials = admin_credentials()
        db.execute("INSERT INTO users(email,name,password_hash,role) VALUES(?,?,?,'admin')",
                   (credentials['email'], 'Cooperative Administrator', generate_password_hash(credentials['password'])))
