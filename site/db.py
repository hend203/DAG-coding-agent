import os
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

DB_PATH = os.environ.get('DB_PATH', 'nti.db')


тена = None  # placeholder to maintain structure

def get_db_connection():
    """Establish an SQLite connection with Row factory and Foreign Keys enabled."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def hash_password(password: str) -> str:
    """Hash a plain-text password using werkzeug.security."""
    return generate_password_hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    """Verify a plain-text password against a stored hash."""
    if not password_hash or not password:
        return False
    return check_password_hash(password_hash, password)


def query_db(query: str, args=(), one: bool = False):
    """Execute a parameterized query and return dictionaries."""
    init_db()
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(query, args)
        rows = cursor.fetchall()
        if one:
            return dict(rows[0]) if rows else None
        return [dict(row) for row in rows]
    finally:
        conn.close()


def execute_db(query: str, args=(), commit: bool = True) -> int:
    """Execute a parameterized mutating query and return the last row ID or rowcount."""
    init_db()
    conn = get_db_connection()
    try:
        cursor = conn.cursor()
        cursor.execute(query, args)
        if commit:
            conn.commit()
        return cursor.lastrowid if cursor.lastrowid else cursor.rowcount
    finally:
        conn.close()


_db_initialized = False


def init_db():
    """Create database tables if they do not exist, seed admin and initial courses if empty."""
    global _db_initialized
    conn = get_db_connection()
    try:
        cursor = conn.cursor()

        # Create users table
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT UNIQUE NOT NULL COLLATE NOCASE,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'admin')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_users_email ON users(email);")

        # Create courses table
        cursor.execute("""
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
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_courses_category ON courses(category);")

        # Create enrollments table
        cursor.execute("""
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
        """)
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_enrollments_user_id ON enrollments(user_id);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_enrollments_course_id ON enrollments(course_id);")

        conn.commit()

        # Seed Admin user from environment variables if provided
        admin_email = os.environ.get('ADMIN_EMAIL')
        admin_password = os.environ.get('ADMIN_PASSWORD')
        if admin_email and admin_password:
            cursor.execute("SELECT id FROM users WHERE email = ?", (admin_email.strip(),))
            admin_row = cursor.fetchone()
            hashed_pw = hash_password(admin_password)
            if admin_row:
                cursor.execute(
                    "UPDATE users SET password_hash = ?, role = 'admin' WHERE id = ?",
                    (hashed_pw, admin_row['id'])
                )
            else:
                cursor.execute(
                    "INSERT INTO users (email, password_hash, full_name, role) VALUES (?, ?, ?, 'admin')",
                    (admin_email.strip(), hashed_pw, "مسؤول المعهد القومي للاتصالات NTI")
                )
            conn.commit()

        # Seed sample courses if courses table is empty
        cursor.execute("SELECT COUNT(*) AS cnt FROM courses")
        course_count = cursor.fetchone()['cnt']
        if course_count == 0:
            sample_courses = [
                (
                    "أساسيات شبكات سيسكو CCNA",
                    "شبكات الاتصالات",
                    "برنامج مكثف لتغطية بروتوكولات التوجيه والتحويل وإدارة الشبكات السلكية واللاسلكية الحديثة وفق معايير سيسكو.",
                    "120 ساعة تدريبية",
                    "[رسوم التدريب: مجاني بدعم الوزارة / يحدد لاحقاً]",
                    "[تاريخ البدء: يحدد لاحقاً]"
                ),
                (
                    "الأمن السيبراني والدفاع الرقمي",
                    "الأمن السيبراني",
                    "دورة متقدمة في تحليل الثغرات الأمنية، واختبار الاختراق الأخلاقي، واستراتيجيات الحماية السيبرانية للبنى التحتية الحيوية.",
                    "90 ساعة تدريبية",
                    "[رسوم التدريب: مجاني بدعم الوزارة / يحدد لاحقاً]",
                    "[تاريخ البدء: يحدد لاحقاً]"
                ),
                (
                    "شبكات الألياف الضوئية المتقدمة (Fiber Optics)",
                    "شبكات الاتصالات",
                    "تدريب عملي على تركيب وصيانة واختبار كابلات الألياف الضوئية وتقنيات FTTx باستخدام أحدث أجهزة القياس واللحام.",
                    "60 ساعة تدريبية",
                    "[رسوم التدريب: مجاني بدعم الوزارة / يحدد لاحقاً]",
                    "[تاريخ البدء: يحدد لاحقاً]"
                ),
                (
                    "تطوير تطبيقات الويب الكاملة (Full Stack Web)",
                    "تطوير البرمجيات",
                    "تأهيل الشباب لبناء تطبيقات الويب الحديثة باستخدام تقنيات الواجهات الأمامية والخلفية وقواعد البيانات السحابية.",
                    "150 ساعة تدريبية",
                    "[رسوم التدريب: مجاني بدعم الوزارة / يحدد لاحقاً]",
                    "[تاريخ البدء: يحدد لاحقاً]"
                ),
                (
                    "الذكاء الاصطناعي وتعلم الآلة (AI & Machine Learning)",
                    "الذكاء الاصطناعي",
                    "مقدمة شاملة لتطبيقات الذكاء الاصطناعي، معالجة اللغات الطبيعية، ورؤية الحاسوب وبناء النماذج الذكية بلغة بايثون.",
                    "100 ساعة تدريبية",
                    "[رسوم التدريب: مجاني بدعم الوزارة / يحدد لاحقاً]",
                    "[تاريخ البدء: يحدد لاحقاً]"
                ),
                (
                    "الحوسبة السحابية وهندسة الأنظمة (Cloud Computing)",
                    "الحوسبة السحابية",
                    "دراسة معمارية الخدمات السحابية، وإدارة الحاويات ونشب التطبيقات السحابية الموسعة وفق معايير مراكز البيانات العالمية.",
                    "80 ساعة تدريبية",
                    "[رسوم التدريب: مجاني بدعم الوزارة / يحدد لاحقاً]",
                    "[تاريخ البدء: يحدد لاحقاً]"
                )
            ]
            cursor.executemany(
                """INSERT INTO courses (title, category, description, duration, price_placeholder, dates_placeholder)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                sample_courses
            )
            conn.commit()

    finally:
        conn.close()
