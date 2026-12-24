import os
import tempfile
import pytest

@pytest.fixture(autouse=True)
def setup_env():
    db_fd, db_path = tempfile.mkstemp()
    os.environ['DB_PATH'] = db_path
    os.environ['SECRET_KEY'] = 'test-secret-key'
    os.environ['ADMIN_EMAIL'] = 'admin@nti.gov.eg'
    os.environ['ADMIN_PASSWORD'] = 'AdminPass123!'
    yield
    os.close(db_fd)
    try:
        os.unlink(db_path)
    except OSError:
        pass

@pytest.fixture
def app():
    from app import app as flask_app
    flask_app.config.update({
        "TESTING": True,
        "SESSION_COOKIE_SECURE": False,
    })
    return flask_app

@pytest.fixture
def client(app):
    return app.test_client()

@pytest.fixture
def csrf_token(client):
    res = client.get('/api/csrf-token')
    data = res.get_json()
    return data.get('csrf_token')

@pytest.fixture
def student_client(client, csrf_token):
    # Register and login a student
    reg_data = {
        "full_name": "طالب تجريبي",
        "email": "student@example.com",
        "password": "student123"
    }
    client.post('/api/auth/register',
                json=reg_data,
                headers={"X-CSRF-Token": csrf_token})
    return client

@pytest.fixture
def admin_client(client, csrf_token):
    login_data = {
        "email": "admin@nti.gov.eg",
        "password": "AdminPass123!"
    }
    client.post('/api/auth/login',
                json=login_data,
                headers={"X-CSRF-Token": csrf_token})
    return client
