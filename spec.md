Build a full website for NTI (National Telecommunication Institute, Egypt).
Language: Arabic (RTL). Responsive.

Pages:
- Landing page: hero, about, training programs, partner academies, contact, footer
- Courses list with search and category filter
- Course details with an "enroll" button
- Register, login, logout
- Student dashboard: my enrollments
- Admin dashboard: add/edit/delete courses, view enrollments

Data (SQLite): users, courses, enrollments.

Auth and security:
- Hash passwords with werkzeug.security
- Session cookies (HttpOnly, SameSite=Lax), CSRF protection
- Roles: student, admin. Check roles on the server
- Admin is created from ADMIN_EMAIL and ADMIN_PASSWORD env vars
- Parameterized SQL only; never insert user text with innerHTML

Content: use clearly marked placeholders for course dates, prices,
phone numbers and logo. Do not invent facts.