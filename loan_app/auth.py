from functools import wraps
from flask import g, jsonify, redirect, request, session, url_for
from werkzeug.exceptions import Forbidden

ROLE_LABELS = {'admin': 'Administrator', 'bookkeeper': 'Bookkeeper',
               'loan_officer': 'Loan Officer', 'member': 'Member'}
STAFF_ROLES = ('admin', 'bookkeeper', 'loan_officer')
PERMISSIONS = {
    'view_members': STAFF_ROLES,
    'manage_members': ('admin', 'bookkeeper'),
    'post_capital': ('admin', 'bookkeeper'),
    'review_loans': ('admin', 'loan_officer'),
    'post_payments': ('admin', 'bookkeeper'),
    'view_reports': STAFF_ROLES,
    'run_pipeline': STAFF_ROLES,
    'manage_staff': ('admin',),
    'submit_application': ('admin', 'member'),
    'checkout': ('admin', 'bookkeeper', 'member'),
}


def can(permission):
    """One permission map for both server endpoints and visible page actions."""
    return bool(g.user and g.user['role'] in PERMISSIONS.get(permission, ()))


def permission_required(permission):
    def decorate(function):
        @wraps(function)
        @signed
        def wrapper(*args, **kwargs):
            if not can(permission):
                raise Forbidden('Your account cannot perform this action.')
            return function(*args, **kwargs)
        return wrapper
    return decorate


def is_api():
    return request.path.startswith('/api/') or request.path == '/xendit/webhook'


def signed(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if not g.user:
            if is_api():
                return jsonify(error='Sign in to continue.'), 401
            return redirect(url_for('web.login'))
        return function(*args, **kwargs)
    return wrapper


def admin_only(function):
    return permission_required('manage_staff')(function)


def owns(loan):
    if g.user['role'] not in ROLE_LABELS or (g.user['role'] == 'member' and loan['member_id'] != g.user['member_id']):
        raise Forbidden('You can view only your own loan records.')
