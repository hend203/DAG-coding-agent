# NTI (National Telecommunication Institute) - Schema & REST API Specification

## 1. Overview
This document defines the SQLite database schema, security mechanisms (CSRF, session cookies, role-based access control), and REST API specifications for the NTI web platform in Arabic (RTL).

---

## 2. Database Schema (SQLite)

### 2.1 Table: `users`
Stores registered individuals, distinguishing between regular students (`student`) and administrators (`admin`).

```sql
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT UNIQUE NOT NULL COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    full_name TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'admin')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);
```

### 2.2 Table: `courses`
Stores training programs and courses offered by NTI. Uses clearly designated placeholders for dates and pricing.

```sql
CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    description TEXT NOT NULL,
    duration TEXT NOT NULL,
    price_placeholder TEXT NOT NULL DEFAULT '[رسوم التدريب: مجاني بدعم الوزارة / يحدد لاحقاً]',
    dates_placeholder TEXT NOT NULL DEFAULT '[تاريخ البدء: يحدد لاحقاً]',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_courses_category ON courses(category);
```

### 2.3 Table: `enrollments`
Associates students with courses they have requested enrollment in.

```sql
CREATE TABLE IF NOT EXISTS enrollments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    course_id INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'confirmed', 'completed', 'cancelled')),
    enrolled_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE,
    UNIQUE(user_id, course_id)
);

CREATE INDEX IF NOT EXISTS idx_enrollments_user_id ON enrollments(user_id);
CREATE INDEX IF NOT EXISTS idx_enrollments_course_id ON enrollments(course_id);
```

---

## 3. Security and Authentication

- **Password Hashing**: Passwords stored using `werkzeug.security.generate_password_hash` (`scrypt` or `pbkdf2:sha256`).
- **Sessions**: Flask session cookies configured with:
  - `SESSION_COOKIE_HTTPONLY = True`
  - `SESSION_COOKIE_SAMESITE = 'Lax'`
  - `SESSION_COOKIE_SECURE = False` (or `True` if running on HTTPS)
- **CSRF Protection**:
  - `GET /api/csrf-token` issues a random 32-byte hex token stored in the server session.
  - Mutating HTTP methods (`POST`, `PUT`, `DELETE`) require the `X-CSRF-Token` header matching `session['csrf_token']`.
- **Access Control Roles**:
  - `student`: Can view courses, enroll, and view their own enrollments.
  - `admin`: Can create/edit/delete courses and inspect all student enrollments.
  - Admin user initialized automatically on startup using `ADMIN_EMAIL` and `ADMIN_PASSWORD` environment variables.

---

## 4. REST API Endpoints Contract

All JSON responses return standardized JSON objects:
- Success: `{"success": true, ...payload}`
- Error: `{"success": false, "error": "<Arabic error description>"}`

### 4.1 Authentication & CSRF

#### `GET /api/csrf-token`
Retrieves or initializes a CSRF token for the active session.
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "csrf_token": "c5f10b..."
  }
  ```

#### `POST /api/auth/register`
Registers a new user account with role `'student'`.
- **Headers**: `X-CSRF-Token: <token>`, `Content-Type: application/json`
- **Request Body**:
  ```json
  {
    "full_name": "أحمد محمود",
    "email": "ahmed@example.com",
    "password": "SecurePass123!"
  }
  ```
- **Response (201 Created)**:
  ```json
  {
    "success": true,
    "message": "تم إنشاء الحساب بنجاح",
    "user": {
      "id": 1,
      "full_name": "أحمد محمود",
      "email": "ahmed@example.com",
      "role": "student"
    }
  }
  ```
- **Response (400 Bad Request)**:
  ```json
  {
    "success": false,
    "error": "البريد الإلكتروني مسجل بالفعل أو البيانات غير صالحة"
  }
  ```

#### `POST /api/auth/login`
Authenticates a user and starts a session.
- **Headers**: `X-CSRF-Token: <token>`, `Content-Type: application/json`
- **Request Body**:
  ```json
  {
    "email": "ahmed@example.com",
    "password": "SecurePass123!"
  }
  ```
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "message": "تم تسجيل الدخول بنجاح",
    "user": {
      "id": 1,
      "full_name": "أحمد محمود",
      "email": "ahmed@example.com",
      "role": "student"
    }
  }
  ```
- **Response (401 Unauthorized)**:
  ```json
  {
    "success": false,
    "error": "بيانات الاعتماد غير صحيحة"
  }
  ```

#### `POST /api/auth/logout`
Terminates the user session.
- **Headers**: `X-CSRF-Token: <token>`
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "message": "تم تسجيل الخروج بنجاح"
  }
  ```

#### `GET /api/auth/me`
Returns current authenticated user details or `null` if unauthenticated.
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "authenticated": true,
    "user": {
      "id": 1,
      "full_name": "أحمد محمود",
      "email": "ahmed@example.com",
      "role": "student"
    }
  }
  ```
- **Response unauthenticated (200 OK)**:
  ```json
  {
    "success": true,
    "authenticated": false,
    "user": null
  }
  ```

---

### 4.2 Courses (Public)

#### `GET /api/courses`
Lists courses with optional query filtering.
- **Query Parameters**:
  - `q` (optional string): search query against course title or description
  - `category` (optional string): filter by course category (e.g., `'شبكات'`, `'أمن سيبراني'`, `'ذكاء اصطناعي'`)
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "courses": [
      {
        "id": 1,
        "title": "أساسيات شبكات سيسكو CCNA",
        "category": "شبكات الاتصالات",
        "description": "برنامج مكثف لتغطية بروتوكولات التوجيه والتنقل وبنية الشبكات الحديثة.",
        "duration": "120 ساعة تدريبية",
        "price_placeholder": "[رسوم التدريب: مجاني بدعم الوزارة / يحدد لاحقاً]",
        "dates_placeholder": "[تاريخ البدء: يحدد لاحقاً]",
        "created_at": "2025-01-10 12:00:00"
      }
    ]
  }
  ```

#### `GET /api/courses/<id>`
Retrieves full information for a single course.
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "course": {
      "id": 1,
      "title": "أساسيات شبكات سيسكو CCNA",
      "category": "شبكات الاتصالات",
      "description": "برنامج مكثف لتغطية بروتوكولات التوجيه والتنقل وبنية الشبكات الحديثة.",
      "duration": "120 ساعة تدريبية",
      "price_placeholder": "[رسوم التدريب: مجاني بدعم الوزارة / يحدد لاحقاً]",
      "dates_placeholder": "[تاريخ البدء: يحدد لاحقاً]",
      "created_at": "2025-01-10 12:00:00"
    }
  }
  ```
- **Response (404 Not Found)**:
  ```json
  {
    "success": false,
    "error": "الدورة التدريبية غير موجودة"
  }
  ```

---

### 4.3 Student Enrollments

#### `POST /api/enrollments`
Enrolls the authenticated student in a course.
- **Access**: Logged-in user (`student` or `admin`).
- **Headers**: `X-CSRF-Token: <token>`, `Content-Type: application/json`
- **Request Body**:
  ```json
  {
    "course_id": 1
  }
  ```
- **Response (201 Created)**:
  ```json
  {
    "success": true,
    "message": "تم تسجيل طلب الالتحاق بالدورة بنجاح",
    "enrollment_id": 4
  }
  ```
- **Response (409 Conflict)**:
  ```json
  {
    "success": false,
    "error": "لقد قمت بالتسجيل في هذه الدورة مسبقاً"
  }
  ```

#### `GET /api/enrollments/my`
Returns all enrollments for the currently authenticated user.
- **Access**: Logged-in user.
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "enrollments": [
      {
        "enrollment_id": 4,
        "status": "pending",
        "enrolled_at": "2025-01-15 10:30:00",
        "course_id": 1,
        "course_title": "أساسيات شبكات سيسكو CCNA",
        "category": "شبكات الاتصالات",
        "duration": "120 ساعة تدريبية",
        "dates_placeholder": "[تاريخ البدء: يحدد لاحقاً]",
        "price_placeholder": "[رسوم التدريب: مجاني بدعم الوزارة / يحدد لاحقاً]"
      }
    ]
  }
  ```

---

### 4.4 Admin Endpoints

#### `POST /api/admin/courses`
Creates a new training course.
- **Access**: Admin only (`role == 'admin'`).
- **Headers**: `X-CSRF-Token: <token>`, `Content-Type: application/json`
- **Request Body**:
  ```json
  {
    "title": "دورة الأمن السيبراني المتقدم",
    "category": "الأمن السيبراني",
    "description": "تحليل الثغرات، اختبار الاختراق، وحماية البنى التحتية الحيوية.",
    "duration": "90 ساعة تدريبية",
    "price_placeholder": "[رسوم التدريب: مجاني بدعم الوزارة / يحدد لاحقاً]",
    "dates_placeholder": "[تاريخ البدء: يحدد لاحقاً]"
  }
  ```
- **Response (201 Created)**:
  ```json
  {
    "success": true,
    "message": "تمت إضافة الدورة بنجاح",
    "course_id": 5
  }
  ```

#### `PUT /api/admin/courses/<id>`
Updates an existing course.
- **Access**: Admin only.
- **Headers**: `X-CSRF-Token: <token>`, `Content-Type: application/json`
- **Request Body**:
  ```json
  {
    "title": "دورة الأمن السيبراني المتقدم - محدث",
    "category": "الأمن السيبراني",
    "description": "تحليل الثغرات والدفاع السيبراني المتقدم.",
    "duration": "100 ساعة تدريبية",
    "price_placeholder": "[رسوم التدريب: مجاني بدعم الوزارة / يحدد لاحقاً]",
    "dates_placeholder": "[تاريخ البدء: يحدد لاحقاً]"
  }
  ```
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "message": "تم تحديث بيانات الدورة بنجاح"
  }
  ```

#### `DELETE /api/admin/courses/<id>`
Deletes a course and its associated enrollments.
- **Access**: Admin only.
- **Headers**: `X-CSRF-Token: <token>`
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "message": "تم حذف الدورة بنجاح"
  }
  ```

#### `GET /api/admin/enrollments`
Retrieves all student enrollments across all courses.
- **Access**: Admin only.
- **Response (200 OK)**:
  ```json
  {
    "success": true,
    "enrollments": [
      {
        "enrollment_id": 1,
        "status": "pending",
        "enrolled_at": "2025-01-15 10:30:00",
        "user_id": 2,
        "student_name": "أحمد محمود",
        "student_email": "ahmed@example.com",
        "course_id": 1,
        "course_title": "أساسيات شبكات سيسكو CCNA",
        "category": "شبكات الاتصالات"
      }
    ]
  }
  ```

---

## 5. Placeholder Guidelines
To strictly adhere to non-invented facts, the following standard placeholders must be used in backend defaults and frontend templates:
- **Phone number**: `[هاتف: 02-XXXXXXX]`
- **Course start dates**: `[تاريخ البدء: يحدد لاحقاً]`
- **Course prices**: `[رسوم التدريب: مجاني بدعم الوزارة / يحدد لاحقاً]`
- **Logo**: Clearly labeled SVG/CSS placeholder `[شعار المعهد القومي للاتصالات NTI]`
