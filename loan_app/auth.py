from functools import wraps
from flask import g, jsonify, redirect, request, session, url_for
from werkzeug.exceptions import Forbidden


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
    @wraps(function)
    @signed
    def wrapper(*args, **kwargs):
        if g.user['role'] != 'admin':
            raise Forbidden('This action requires a cooperative officer account.')
        return function(*args, **kwargs)
    return wrapper


def owns(loan):
    if g.user['role'] != 'admin' and loan['member_id'] != g.user['member_id']:
        raise Forbidden('You can view only your own loan records.')
