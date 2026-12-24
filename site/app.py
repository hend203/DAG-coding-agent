import os
from flask import Flask, jsonify, request, send_from_directory, session
from werkzeug.security import generate_password_hash

from db import init_db, query_db, execute_db, verify_password
from auth_utils import (
    generate_csrf_token,
    verify_csrf,
    csrf_protect,
    login_user,
    logout_user,
    get_current_user,
    login_required,
    admin_required
)

app = Flask(__name__, static_folder='static', static_url_path='/static')

# Configure Flask Secret Key
app.secret_key = os.environ.get('SECRET_KEY', os.urandom(32))

# Secure Session Cookies Configuration
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = os.environ.get('SESSION_COOKIE_SECURE', 'False').lower() in ('true', '1', 'yes')

# Initialize Database and Seed Data
init_db()


# ============================================================================
# Static Frontend Route Delivery
# ============================================================================

@app.route('/')
def serve_index():
    """Serve the single-page frontend application (index.html)."""
    return send_from_directory(app.static_folder, 'index.html')


# ============================================================================
# CSRF Token Endpoint
# ============================================================================

@app.route('/api/csrf-token', methods=['GET'])
def get_csrf_token():
    """Provide CSRF token to the client session."""
    token = generate_csrf_token()
    return jsonify({
        'success': True,
        'csrf_token': token
    }), 200


# ============================================================================
# Authentication & Session Endpoints
# ============================================================================

@app.route('/api/auth/register', methods=['POST'])
@csrf_protect
def api_register():
    """Register a new student account."""
    data = request.get_json() or {}
    full_name = (data.get('full_name') or '').strip()
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''

    if not full_name or not email or not password or len(password) < 6:
        return jsonify({
            'success': False,
            'error': 'البيانات غير صالحة. يرجى إدخال الاسم، البريد الإلكتروني، وكلمة مرور تتكون من 6 أحرف على الأقل.'
        }), 400

    # Check if email exists
    existing = query_db("SELECT id FROM users WHERE email = ?", (email,), one=True)
    if existing:
        return jsonify({
            'success': False,
            'error': 'البريد الإلكتروني مسجل بالفعل. يرجى استخدام بريد آخر أو تسجيل الدخول.'
        }), 400

    password_hash = generate_password_hash(password)
    try:
        user_id = execute_db(
            "INSERT INTO users (email, password_hash, full_name, role) VALUES (?, ?, ?, 'student')",
            (email, password_hash, full_name)
        )
    except Exception as e:
        return jsonify({
            'success': False,
            'error': 'حدث خطأ أثناء إنشاء الحساب. يرجى المحاولة لاحقاً.'
        }), 500

    user_dict = {
        'id': user_id,
        'email': email,
        'full_name': full_name,
        'role': 'student'
    }
    login_user(user_dict)

    return jsonify({
        'success': True,
        'message': 'تم إنشاء الحساب بنجاح',
        'user': user_dict,
        'csrf_token': session.get('csrf_token')
    }), 201


@app.route('/api/auth/login', methods=['POST'])
@csrf_protect
def api_login():
    """Authenticate a user and start a session."""
    data = request.get_json() or {}
    email = (data.get('email') or '').strip().lower()
    password = data.get('password') or ''

    if not email or not password:
        return jsonify({
            'success': False,
            'error': 'يرجى إدخال البريد الإلكتروني وكلمة المرور'
        }), 400

    user = query_db("SELECT * FROM users WHERE email = ?", (email,), one=True)
    if not user or not verify_password(user['password_hash'], password):
        return jsonify({
            'success': False,
            'error': 'بيانات الاعتماد غير صحيحة. يرجى التحقق من البريد الإلكتروني وكلمة المرور.'
        }), 401

    user_dict = {
        'id': user['id'],
        'email': user['email'],
        'full_name': user['full_name'],
        'role': user['role']
    }
    login_user(user_dict)

    return jsonify({
        'success': True,
        'message': 'تم تسجيل الدخول بنجاح',
        'user': user_dict,
        'csrf_token': session.get('csrf_token')
    }), 200


@app.route('/api/auth/logout', methods=['POST'])
@csrf_protect
def api_logout():
    """Terminate the authenticated session."""
    logout_user()
    return jsonify({
        'success': True,
        'message': 'تم تسجيل الخروج بنجاح',
        'csrf_token': session.get('csrf_token')
    }), 200


@app.route('/api/auth/me', methods=['GET'])
def api_auth_me():
    """Return current authenticated user details or null."""
    user = get_current_user()
    if user:
        return jsonify({
            'success': True,
            'authenticated': True,
            'user': user
        }), 200
    else:
        return jsonify({
            'success': True,
            'authenticated': False,
            'user': None
        }), 200


# ============================================================================
# Courses Endpoints (Public)
# ============================================================================

@app.route('/api/courses', methods=['GET'])
def api_list_courses():
    """List all training courses with optional search (q) and category filters."""
    q = (request.args.get('q') or '').strip()
    category = (request.args.get('category') or '').strip()

    query = "SELECT * FROM courses WHERE 1=1"
    params = []

    if q:
        query += " AND (title LIKE ? OR description LIKE ?)"
        like_term = f"%{q}%"
        params.extend([like_term, like_term])

    if category:
        query += " AND category = ?"
        params.append(category)

    query += " ORDER BY created_at DESC"

    courses = query_db(query, tuple(params))
    return jsonify({
        'success': True,
        'courses': courses
    }), 200


@app.route('/api/courses/<int:course_id>', methods=['GET'])
def api_get_course(course_id):
    """Retrieve full details for a specific training course."""
    course = query_db("SELECT * FROM courses WHERE id = ?", (course_id,), one=True)
    if not course:
        return jsonify({
            'success': False,
            'error': 'الدورة التدريبية غير موجودة'
        }), 404

    return jsonify({
        'success': True,
        'course': course
    }), 200


# ============================================================================
# Student Enrollments Endpoints
# ============================================================================

@app.route('/api/enrollments', methods=['POST'])
@login_required
@csrf_protect
def api_create_enrollment():
    """Enroll the authenticated student in a training course."""
    user = get_current_user()
    data = request.get_json() or {}
    course_id = data.get('course_id')

    if not course_id:
        return jsonify({
            'success': False,
            'error': 'رقم الدورة التدريبية مطلوب'
        }), 400

    # Verify course exists
    course = query_db("SELECT id FROM courses WHERE id = ?", (course_id,), one=True)
    if not course:
        return jsonify({
            'success': False,
            'error': 'الدورة التدريبية المحددة غير موجودة'
        }), 404

    # Check existing enrollment
    existing = query_db(
        "SELECT id FROM enrollments WHERE user_id = ? AND course_id = ?",
        (user['id'], course_id),
        one=True
    )
    if existing:
        return jsonify({
            'success': False,
            'error': 'لقد قمت بالتسجيل في هذه الدورة مسبقاً'
        }), 409

    try:
        enrollment_id = execute_db(
            "INSERT INTO enrollments (user_id, course_id, status) VALUES (?, ?, 'pending')",
            (user['id'], course_id)
        )
    except Exception as e:
        return jsonify({
            'success': False,
            'error': 'تعذر إتمام طلب الالتحاق. يرجى المحاولة لاحقاً.'
        }), 500

    return jsonify({
        'success': True,
        'message': 'تم تسجيل طلب الالتحاق بالدورة بنجاح',
        'enrollment_id': enrollment_id
    }), 201


@app.route('/api/enrollments/my', methods=['GET'])
@login_required
def api_my_enrollments():
    """Return all enrollments for the currently authenticated student."""
    user = get_current_user()
    query = """
        SELECT e.id AS enrollment_id, e.status, e.enrolled_at,
               c.id AS course_id, c.title AS course_title, c.category,
               c.duration, c.dates_placeholder, c.price_placeholder
        FROM enrollments e
        JOIN courses c ON e.course_id = c.id
        WHERE e.user_id = ?
        ORDER BY e.enrolled_at DESC
    """
    enrollments = query_db(query, (user['id'],))
    return jsonify({
        'success': True,
        'enrollments': enrollments
    }), 200


# ============================================================================
# Admin Endpoints (Courses & Enrollments Management)
# ============================================================================

@app.route('/api/admin/courses', methods=['POST'])
@admin_required
@csrf_protect
def api_admin_create_course():
    """Create a new training course (Admin only)."""
    data = request.get_json() or {}
    title = (data.get('title') or '').strip()
    category = (data.get('category') or '').strip()
    description = (data.get('description') or '').strip()
    duration = (data.get('duration') or '').strip()
    price_placeholder = (data.get('price_placeholder') or '[رسوم التدريب: مجاني بدعم الوزارة / يحدد لاحقاً]').strip()
    dates_placeholder = (data.get('dates_placeholder') or '[تاريخ البدء: يحدد لاحقاً]').strip()

    if not title or not category or not description or not duration:
        return jsonify({
            'success': False,
            'error': 'جميع الحقول الأساسية (العنوان، التصنيف، الوصف، المدة) مطلوبة'
        }), 400

    try:
        course_id = execute_db(
            """INSERT INTO courses (title, category, description, duration, price_placeholder, dates_placeholder)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (title, category, description, duration, price_placeholder, dates_placeholder)
        )
    except Exception as e:
        return jsonify({
            'success': False,
            'error': 'تعذر إضافة الدورة التدريبية'
        }), 500

    return jsonify({
        'success': True,
        'message': 'تمت إضافة الدورة بنجاح',
        'course_id': course_id
    }), 201


@app.route('/api/admin/courses/<int:course_id>', methods=['PUT'])
@admin_required
@csrf_protect
def api_admin_update_course(course_id):
    """Update an existing training course (Admin only)."""
    course = query_db("SELECT id FROM courses WHERE id = ?", (course_id,), one=True)
    if not course:
        return jsonify({
            'success': False,
            'error': 'الدورة التدريبية غير موجودة'
        }), 404

    data = request.get_json() or {}
    title = (data.get('title') or '').strip()
    category = (data.get('category') or '').strip()
    description = (data.get('description') or '').strip()
    duration = (data.get('duration') or '').strip()
    price_placeholder = (data.get('price_placeholder') or '[رسوم التدريب: مجاني بدعم الوزارة / يحدد لاحقاً]').strip()
    dates_placeholder = (data.get('dates_placeholder') or '[تاريخ البدء: يحدد لاحقاً]').strip()

    if not title or not category or not description or not duration:
        return jsonify({
            'success': False,
            'error': 'جميع الحقول الأساسية مطلوبة'
        }), 400

    try:
        execute_db(
            """UPDATE courses SET title = ?, category = ?, description = ?, duration = ?,
                   price_placeholder = ?, dates_placeholder = ? WHERE id = ?""",
            (title, category, description, duration, price_placeholder, dates_placeholder, course_id)
        )
    except Exception as e:
        return jsonify({
            'success': False,
            'error': 'تعذر تحديث بيانات الدورة التدريبية'
        }), 500

    return jsonify({
        'success': True,
        'message': 'تم تحديث بيانات الدورة بنجاح'
    }), 200


@app.route('/api/admin/courses/<int:course_id>', methods=['DELETE'])
@admin_required
@csrf_protect
def api_admin_delete_course(course_id):
    """Delete a training course and cascade enrollments (Admin only)."""
    course = query_db("SELECT id FROM courses WHERE id = ?", (course_id,), one=True)
    if not course:
        return jsonify({
            'success': False,
            'error': 'الدورة التدريبية غير موجودة'
        }), 404

    try:
        execute_db("DELETE FROM courses WHERE id = ?", (course_id,))
    except Exception as e:
        return jsonify({
            'success': False,
            'error': 'تعذر حذف الدورة التدريبية'
        }), 500

    return jsonify({
        'success': True,
        'message': 'تم حذف الدورة بنجاح'
    }), 200


@app.route('/api/admin/enrollments', methods=['GET'])
@admin_required
def api_admin_list_enrollments():
    """Retrieve all student enrollments across all courses with user and course details (Admin only)."""
    query = """
        SELECT e.id AS enrollment_id, e.status, e.enrolled_at,
               u.id AS user_id, u.full_name AS student_name, u.email AS student_email,
               c.id AS course_id, c.title AS course_title, c.category
        FROM enrollments e
        JOIN users u ON e.user_id = u.id
        JOIN courses c ON e.course_id = c.id
        ORDER BY e.enrolled_at DESC
    """
    enrollments = query_db(query)
    return jsonify({
        'success': True,
        'enrollments': enrollments
    }), 200


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 8000))
    app.run(host='0.0.0.0', port=port, debug=False)
