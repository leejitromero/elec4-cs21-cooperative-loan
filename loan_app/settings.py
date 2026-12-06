"""Validate hosting settings and keep local sessions stable across restarts."""
from pathlib import Path
import secrets
from urllib.parse import urlparse


def configure(app):
    if app.config['APP_ENV'] not in {'development', 'production'}:
        raise RuntimeError('APP_ENV must be development or production.')
    production = app.config['APP_ENV'] == 'production'
    secret = app.config.get('SECRET_KEY')
    if production and (not secret or len(secret) < 32):
        raise RuntimeError('Production requires FLASK_SECRET with at least 32 characters.')
    if production and not app.config['SESSION_COOKIE_SECURE']:
        raise RuntimeError('Production requires COOKIE_SECURE=true and HTTPS.')
    remote = app.config.get('TURSO_DATABASE_URL')
    if remote:
        parsed = urlparse(remote)
        if parsed.scheme not in {'https', 'libsql', 'turso'} or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment or parsed.path not in {'', '/'}:
            raise RuntimeError('TURSO_DATABASE_URL must be a secure database endpoint without embedded credentials.')
        if not app.config.get('TURSO_AUTH_TOKEN'):
            raise RuntimeError('Remote storage requires TURSO_AUTH_TOKEN.')
        if not app.config.get('ADMIN_EMAIL') or not 10 <= len(app.config.get('ADMIN_PASSWORD', '')) <= 128:
            raise RuntimeError('Remote storage requires ADMIN_EMAIL and a stable ADMIN_PASSWORD of 10 to 128 characters.')
    if app.config.get('VERCEL_RUNTIME') and (not production or not remote):
        raise RuntimeError('Vercel requires APP_ENV=production and persistent Turso storage. A local /tmp SQLite file is not a durable ledger.')
    if not secret:
        path = Path(app.config['DATABASE']).resolve().parent / 'session.key'
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with path.open('x', encoding='ascii') as stream:
                stream.write(secrets.token_hex(32))
        except FileExistsError:
            pass
        secret = path.read_text(encoding='ascii').strip()
        if len(secret) < 32:
            raise RuntimeError('Local session.key is invalid. Set FLASK_SECRET explicitly.')
        app.config['SECRET_KEY'] = secret
