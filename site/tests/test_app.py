def test_serve_index(client):
    response = client.get('/')
    assert response.status_code == 200

def test_csrf_token(client):
    response = client.get('/api/csrf-token')
    assert response.status_code == 200
    data = response.get_json()
    assert data['success'] is True
    assert 'csrf_token' in data

def test_register_and_login(client, csrf_token):
    # Register
    reg_data = {
        "full_name": "أحمد محمود",
        "email": "ahmed@example.com",
        "password": "password123"
    }
    res = client.post('/api/auth/register',
                      json=reg_data,
                      headers={"X-CSRF-Token": csrf_token})
    assert res.status_code == 201
    data = res.get_json()
    assert data['success'] is True

    # Logout
    res_logout = client.post('/api/auth/logout', headers={"X-CSRF-Token": csrf_token})
    assert res_logout.status_code == 200
    csrf_token = client.get('/api/csrf-token').get_json()['csrf_token']

    # Login
    login_data = {
        "email": "ahmed@example.com",
        "password": "password123"
    }
    res_login = client.post('/api/auth/login',
                            json=login_data,
                            headers={"X-CSRF-Token": csrf_token})
    assert res_login.status_code == 200
    assert res_login.get_json()['success'] is True

def test_courses_endpoints(client):
    # List courses
    res = client.get('/api/courses')
    assert res.status_code == 200
    data = res.get_json()
    assert data['success'] is True
    assert isinstance(data['courses'], list)
    assert len(data['courses']) > 0

    course_id = data['courses'][0]['id']
    res_single = client.get(f'/api/courses/{course_id}')
    assert res_single.status_code == 200
    assert res_single.get_json()['course']['id'] == course_id

def test_enrollment_flow(student_client, csrf_token):
    # Get a course id
    res_courses = student_client.get('/api/courses')
    courses = res_courses.get_json()['courses']
    course_id = courses[0]['id']

    # Enroll
    res_enroll = student_client.post('/api/enrollments',
                                     json={"course_id": course_id},
                                     headers={"X-CSRF-Token": csrf_token})
    assert res_enroll.status_code == 201
    assert res_enroll.get_json()['success'] is True

    # Duplicate enrollment (Conflict)
    res_dup = student_client.post('/api/enrollments',
                                   json={"course_id": course_id},
                                   headers={"X-CSRF-Token": csrf_token})
    assert res_dup.status_code == 409

    # My enrollments
    res_my = student_client.get('/api/enrollments/my')
    assert res_my.status_code == 200
    assert len(res_my.get_json()['enrollments']) > 0

def test_admin_course_crud(admin_client, csrf_token):
    # Create course
    new_course = {
        "title": "دورة اختبار تجريبية",
        "category": "الأمن السيبراني",
        "description": "وصف تجريبي للدورة",
        "duration": "40 ساعة تدريبية"
    }
    res_create = admin_client.post('/api/admin/courses',
                                   json=new_course,
                                   headers={"X-CSRF-Token": csrf_token})
    assert res_create.status_code == 201
    course_id = res_create.get_json()['course_id']

    # Update course
    updated_course = {
        "title": "دورة اختبار محدثة",
        "category": "الأمن السيبراني",
        "description": "وصف محدث",
        "duration": "50 ساعة تدريبية"
    }
    res_update = admin_client.put(f'/api/admin/courses/{course_id}',
                                  json=updated_course,
                                  headers={"X-CSRF-Token": csrf_token})
    assert res_update.status_code == 200

    # List admin enrollments
    res_admin_env = admin_client.get('/api/admin/enrollments')
    assert res_admin_env.status_code == 200

    # Delete course
    res_del = admin_client.delete(f'/api/admin/courses/{course_id}',
                                  headers={"X-CSRF-Token": csrf_token})
    assert res_del.status_code == 200
