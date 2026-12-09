"""Python-only Flask application entry point and application factory."""
from datetime import timedelta
from pathlib import Path
import hmac
import os
import secrets
import sqlite3

from dotenv import load_dotenv
from flask import Flask, g, jsonify, render_template, request, session
from werkzeug.exceptions import HTTPException, BadRequest

from config import BASE_DIR, DB_PATH, RUNTIME_DIR, TEAM_MEMBERS
from loan_app.auth import is_api, can, ROLE_LABELS
from loan_app.calculations import ValidationError
from loan_app.db import connect, init_db, ensure_admin, DatabaseUnavailableError
from loan_app.domain import ConflictError
from loan_app.services import HolidayServiceError, PaymentServiceError
from loan_app.settings import configure


def create_app(test_config=None):
    load_dotenv(BASE_DIR / '.env')
    app = Flask(__name__, template_folder='loan_app/templates', static_folder='loan_app/static')
    app.config.update(SECRET_KEY=os.getenv('FLASK_SECRET'), DATABASE=os.getenv('DATABASE_PATH') or str(DB_PATH),
                      APP_ENV=os.getenv('APP_ENV', 'development'),
                      SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                      SESSION_COOKIE_SECURE=os.getenv('COOKIE_SECURE', 'false').lower() == 'true',
                      PERMANENT_SESSION_LIFETIME=timedelta(hours=4), MAX_CONTENT_LENGTH=1_100_000,
                      LOAD_SAMPLES=False,
                      XENDIT_SECRET_KEY=os.getenv('XENDIT_SECRET_KEY', ''),
                      XENDIT_CALLBACK_TOKEN=os.getenv('XENDIT_CALLBACK_TOKEN', ''),
                      LIVE_URL=os.getenv('LIVE_URL', ''), HOLIDAY_FALLBACK=True,
                      VERCEL_RUNTIME=os.getenv('VERCEL') == '1', INITIALIZE_DB=os.getenv('VERCEL') != '1',
                      TURSO_DATABASE_URL=os.getenv('TURSO_DATABASE_URL', ''), TURSO_AUTH_TOKEN=os.getenv('TURSO_AUTH_TOKEN', ''),
                      ADMIN_EMAIL=os.getenv('ADMIN_EMAIL', 'admin@coop.local'), ADMIN_PASSWORD=os.getenv('ADMIN_PASSWORD', ''),
                      HOLIDAY_CACHE=RUNTIME_DIR / 'holidays')
    if test_config:
        app.config.update(test_config)
    configure(app)
    if app.config['INITIALIZE_DB']:
        with app.app_context():
            init_db()
            if app.config['LOAD_SAMPLES']:
                from scripts.seed import seed_samples, seed_capital_and_applications
                seed_samples()
                seed_capital_and_applications()
            else:
                ensure_admin()

    @app.before_request
    def session_and_csrf():
        g.user = None
        if session.get('user_id'):
            with connect() as db:
                row = db.execute('SELECT id,name,email,role,member_id FROM users WHERE id=?', (session['user_id'],)).fetchone()
                g.user = dict(row) if row else None
        if 'csrf_token' not in session:
            session['csrf_token'] = secrets.token_hex(32)
        if request.method in {'POST', 'PUT', 'PATCH', 'DELETE'} and request.path != '/xendit/webhook':
            token = request.headers.get('X-CSRF-Token') or request.form.get('csrf_token', '')
            if not isinstance(token, str) or not hmac.compare_digest(token.encode('utf-8'), session['csrf_token'].encode('utf-8')):
                raise BadRequest('Your form session expired. Refresh the page and try again.')

    @app.context_processor
    def shared_context():
        return {'current_user': g.user, 'csrf_token': session.get('csrf_token', ''), 'team_members': TEAM_MEMBERS,
                'can': can, 'role_labels': ROLE_LABELS,
                'payment_enabled': bool(app.config['XENDIT_SECRET_KEY'].startswith('xnd_development_') and app.config['XENDIT_CALLBACK_TOKEN'])}

    @app.template_filter('peso')
    def peso(value):
        return f'₱{float(value or 0):,.2f}'

    @app.errorhandler(HTTPException)
    def http_error(error):
        if is_api():
            return jsonify(error=error.description), error.code
        return render_template('error.html', message=error.description, code=error.code), error.code

    def domain_error(error):
        if isinstance(error, (ConflictError, sqlite3.IntegrityError)):
            status = 409
        elif isinstance(error, (HolidayServiceError, PaymentServiceError, DatabaseUnavailableError)):
            status = 503
        else:
            status = 400
        message = 'That member number, email or payment reference already exists, or the record is in use.' if isinstance(error, sqlite3.IntegrityError) else str(error)
        if is_api():
            return jsonify(error=message), status
        return render_template('error.html', message=message, code=status), status

    for exception in (ValidationError, ConflictError, sqlite3.IntegrityError, HolidayServiceError, PaymentServiceError, DatabaseUnavailableError):
        app.register_error_handler(exception, domain_error)

    @app.errorhandler(500)
    def internal_error(error):
        if is_api():
            return jsonify(error='Something went wrong. Retry or contact your cooperative officer.'), 500
        return render_template('error.html', message='Something went wrong. Please retry.', code=500), 500

    @app.after_request
    def headers(response):
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'SAMEORIGIN'
        response.headers['Referrer-Policy'] = 'same-origin'
        response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; base-uri 'self'; form-action 'self'; frame-ancestors 'self'"
        if g.get('user') or request.path == '/login':
            response.headers['Cache-Control'] = 'no-store'
        return response

    from loan_app.api import api
    from loan_app.web import web
    app.register_blueprint(api)
    app.register_blueprint(web)
    return app


app = create_app()

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=int(os.getenv('PORT', '5001')), debug=os.getenv('FLASK_DEBUG') == '1')
