import secrets
from functools import wraps
from flask import session, request, jsonify


def generate_csrf_token() -> str:
    """Retrieve the current CSRF token from session or generate a new 32-byte hex string."""
    if 'csrf_token' not in session:
        session['csrf_token'] = secrets.token_hex(32)
    return session['csrf_token']


def validate_csrf_token(token: str) -> bool:
    """Securely validate the provided token against the session-stored CSRF token."""
    session_token = session.get('csrf_token')
    if not session_token or not token:
        return False
    return secrets.compare_digest(session_token, token)


def verify_csrf():
    """Validate CSRF token sent via 'X-CSRF-Token' request header."""
    token = request.headers.get('X-CSRF-Token') or request.form.get('csrf_token')
    return validate_csrf_token(token)


def csrf_protect(f):
    """Decorator to enforce CSRF token validation on mutating endpoints."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if request.method in ['POST', 'PUT', 'DELETE', 'PATCH']:
            if not verify_csrf():
                return jsonify({
                    'success': False,
                    'error': 'رمز الحماية ضد التزوير (CSRF Token) غير صالح أو مفقود. يرجى تحديث الصفحة والمحاولة مجدداً.'
                }), 403
        return f(*args, **kwargs)
    return decorated_function


def login_user(user_dict: dict):
    """Persist authenticated user information into the session."""
    session['user_id'] = user_dict['id']
    session['email'] = user_dict['email']
    session['full_name'] = user_dict['full_name']
    session['role'] = user_dict['role']
    # Generate/ensure CSRF token upon login
    generate_csrf_token()


def logout_user():
    """Clear authenticated user attributes from session while preserving fresh CSRF token."""
    session.pop('user_id', None)
    session.pop('email', None)
    session.pop('full_name', None)
    session.pop('role', None)
    session['csrf_token'] = secrets.token_hex(32)


def get_current_user():
    """Return the currently logged-in user dictionary from session or None."""
    if not session.get('user_id'):
        return None
    return {
        'id': session.get('user_id'),
        'email': session.get('email'),
        'full_name': session.get('full_name'),
        'role': session.get('role', 'student')
    }


def login_required(f):
    """Decorator ensuring the request is made by an authenticated user."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('user_id'):
            return jsonify({
                'success': False,
                'error': 'يرجى تسجيل الدخول للوصول إلى هذه الخدمة'
            }), 401
        return f(*args, **kwargs)
    return decorated_function


def admin_required(f):
    """Decorator ensuring the request is made by a user with the 'admin' role."""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('user_id'):
            return jsonify({
                'success': False,
                'error': 'يرجى تسجيل الدخول أولاً'
            }), 401
        if session.get('role') != 'admin':
            return jsonify({
                'success': False,
                'error': 'غير مصرح: هذه العملية تتطلب صلاحيات إدارة النظام'
            }), 403
        return f(*args, **kwargs)
    return decorated_function
