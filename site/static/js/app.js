(function () {
  'use strict';
  const api = window.NTIApi;
  const $ = (id) => document.getElementById(id);
  let user = null;
  let timer;

  // Safe DOM builder: text is always set with textContent
  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined && text !== null) node.textContent = text;
    return node;
  }
  function button(text, cls, onClick) {
    const b = el('button', cls, text);
    b.type = 'button';
    b.addEventListener('click', onClick);
    return b;
  }
  function toast(message, type = 'success') {
    const box = el('div', `alert alert-${type}`, message);
    $('alert-container').appendChild(box);
    setTimeout(() => box.remove(), 4000);
  }
  function fail(err) {
    if (err.status === 401 && user) {
      setUser(null);
      showAuth('login');
    }
    toast(err.message, 'danger');
  }
  function fillRows(tbody, rows, columns, empty) {
    tbody.replaceChildren();
    if (!rows.length) {
      const td = el('td', '', empty);
      td.colSpan = tbody.closest('table').querySelectorAll('th').length;
      const tr = el('tr');
      tr.appendChild(td);
      tbody.appendChild(tr);
    }
    rows.forEach((row) => {
      const tr = el('tr');
      columns.forEach((col) => {
        const value = col(row);
        const td = el('td');
        if (value instanceof Node) td.appendChild(value);
        else td.textContent = value ?? '';
        tr.appendChild(td);
      });
      tbody.appendChild(tr);
    });
  }
  const statusText = (s) =>
    ({ pending: 'قيد المراجعة', approved: 'مقبول', rejected: 'مرفوض' }[s] || s);

  // ---------- Views and user ----------
  function showView(id) {
    if (id === 'student-dashboard-view' && !user) return showAuth('login');
    if (id === 'admin-dashboard-view' && user?.role !== 'admin') id = 'landing-view';
    document.querySelectorAll('.view-section').forEach((s) => {
      s.classList.toggle('active', s.id === id);
    });
    document.querySelectorAll('.nav-link').forEach((a) => {
      a.classList.toggle('active', a.dataset.view === id && a.getAttribute('href') === '#');
    });
    window.scrollTo(0, 0);
    if (id === 'courses-view') loadCourses();
    if (id === 'student-dashboard-view') loadMine();
    if (id === 'admin-dashboard-view') loadAdmin();
  }
  function showAuth(tab) {
    showView('auth-view');
    const login = tab !== 'register';
    $('login-form-container').style.display = login ? '' : 'none';
    $('register-form-container').style.display = login ? 'none' : '';
    $('tab-login-btn').classList.toggle('active', login);
    $('tab-register-btn').classList.toggle('active', !login);
  }
  function setUser(next) {
    user = next;
    const show = (selector, visible) =>
      document.querySelectorAll(selector).forEach((n) => {
        n.style.display = visible ? '' : 'none';
      });
    show('.nav-auth-guest', !user);
    show('.nav-auth-user', !!user);
    show('.student-only', user?.role === 'student');
    show('.admin-only', user?.role === 'admin');
    $('user-display-name').textContent = user ? user.full_name : '';
  }

  // ---------- Courses ----------
  async function loadCourses() {
    try {
      const { courses } = await api.fetchCourses(
        $('course-search-input').value.trim(), $('course-category-filter').value);
      const grid = $('courses-grid-container');
      grid.replaceChildren();
      if (!courses.length) grid.appendChild(el('p', '', 'لا توجد دورات متاحة حالياً.'));
      courses.forEach((c) => {
        const card = el('div', 'program-card course-card');
        const body = el('div', 'program-body');
        body.append(el('p', '', c.category), el('p', '', c.description),
          button('التفاصيل', 'btn btn-outline btn-sm', () => openCourse(c.id)));
        card.append(el('div', 'program-header', c.title), body);
        grid.appendChild(card);
      });
    } catch (err) { fail(err); }
  }
  async function openCourse(id) {
    try {
      const { course } = await api.fetchCourseById(id);
      const box = $('course-detail-container');
      box.replaceChildren(
        el('h2', '', course.title),
        el('p', '', `التخصص: ${course.category}`),
        el('p', '', course.description),
        el('p', '', `المدة: ${course.duration}`),
        el('p', '', course.dates_placeholder),
        el('p', '', course.price_placeholder));
      if (user?.role !== 'admin') {
        box.appendChild(button('التحق بالدورة', 'btn btn-primary', () => enroll(id)));
      }
      showView('course-detail-view');
    } catch (err) { fail(err); }
  }
  async function enroll(id) {
    if (!user) return showAuth('login');
    try {
      toast((await api.enrollCourse(id)).message);
      showView('student-dashboard-view');
    } catch (err) { fail(err); }
  }

  // ---------- Dashboards ----------
  async function loadMine() {
    try {
      const { enrollments } = await api.fetchMyEnrollments();
      fillRows($('student-enrollments-tbody'), enrollments, [
        (e) => e.enrollment_id, (e) => e.course_title, (e) => e.category,
        (e) => e.duration, (e) => e.dates_placeholder, (e) => e.price_placeholder,
        (e) => statusText(e.status), (e) => e.enrolled_at,
      ], 'لم تسجل في أي دورة بعد.');
    } catch (err) { fail(err); }
  }
  async function loadAdmin() {
    try {
      const [{ courses }, { enrollments }] = await Promise.all(
        [api.fetchCourses(), api.fetchAdminEnrollments()]);
      fillRows($('admin-courses-tbody'), courses, [
        (c) => c.id, (c) => c.title, (c) => c.category, (c) => c.duration,
        (c) => c.price_placeholder, (c) => c.dates_placeholder,
        (c) => {
          const actions = el('div');
          actions.append(
            button('تعديل', 'btn btn-outline btn-sm', () => openModal(c)),
            button('حذف', 'btn btn-outline btn-sm', () => removeCourse(c)));
          return actions;
        },
      ], 'لا توجد دورات.');
      fillRows($('admin-enrollments-tbody'), enrollments, [
        (e) => e.enrollment_id, (e) => e.student_name, (e) => e.student_email,
        (e) => e.course_title, (e) => e.category, (e) => e.enrolled_at,
        (e) => statusText(e.status),
      ], 'لا توجد طلبات.');
    } catch (err) { fail(err); }
  }

  // ---------- Course modal ----------
  const fields = {
    title: 'course-title-input', category: 'course-category-input',
    duration: 'course-duration-input', price_placeholder: 'course-price-input',
    dates_placeholder: 'course-dates-input', description: 'course-desc-input',
  };
  function toggleModal(open) {
    const modal = $('course-modal');
    ['active', 'show', 'open'].forEach((c) => modal.classList.toggle(c, open));
    modal.style.display = open ? 'flex' : 'none';
  }
  function openModal(course) {
    $('course-form').reset();
    $('course-id-input').value = course ? course.id : '';
    $('modal-course-title-text').textContent = course ? 'تعديل الدورة' : 'إضافة دورة جديدة';
    if (course) {
      Object.entries(fields).forEach(([key, id]) => { $(id).value = course[key] || ''; });
    }
    toggleModal(true);
  }
  async function saveCourse() {
    const data = {};
    Object.entries(fields).forEach(([key, id]) => { data[key] = $(id).value.trim(); });
    const id = $('course-id-input').value;
    try {
      const res = id ? await api.updateCourse(id, data) : await api.createCourse(data);
      toast(res.message);
      toggleModal(false);
      loadAdmin();
    } catch (err) { fail(err); }
  }
  async function removeCourse(course) {
    if (!window.confirm(`حذف الدورة "${course.title}"؟`)) return;
    try {
      toast((await api.deleteCourse(course.id)).message);
      loadAdmin();
    } catch (err) { fail(err); }
  }

  // ---------- Events ----------
  function onSubmit(id, handler) {
    $(id).addEventListener('submit', (e) => { e.preventDefault(); handler(); });
  }
  async function signIn(request, form) {
    try {
      const res = await request();
      setUser(res.user);
      $(form).reset();
      toast(res.message);
      showView(res.user.role === 'admin' ? 'admin-dashboard-view' : 'courses-view');
    } catch (err) { fail(err); }
  }

  document.addEventListener('DOMContentLoaded', async () => {
    document.addEventListener('click', (e) => {
      const target = e.target.closest('[data-view]');
      if (!target) return;
      e.preventDefault();
      if (target.dataset.view === 'auth-view') return showAuth(target.dataset.tab);
      showView(target.dataset.view);
      if (target.getAttribute('href') === '#contact-section') {
        $('contact-section').scrollIntoView({ behavior: 'smooth' });
      }
    });
    $('tab-login-btn').addEventListener('click', () => showAuth('login'));
    $('tab-register-btn').addEventListener('click', () => showAuth('register'));
    onSubmit('login-form', () => signIn(() =>
      api.login($('login-email').value, $('login-password').value), 'login-form'));
    onSubmit('register-form', () => signIn(() =>
      api.register($('reg-fullname').value, $('reg-email').value,
        $('reg-password').value), 'register-form'));
    $('logout-btn').addEventListener('click', async () => {
      try {
        await api.logout();
        setUser(null);
        showView('landing-view');
      } catch (err) { fail(err); }
    });
    $('course-search-input').addEventListener('input', () => {
      clearTimeout(timer);
      timer = setTimeout(loadCourses, 300);
    });
    $('course-category-filter').addEventListener('change', loadCourses);
    $('btn-open-add-course-modal').addEventListener('click', () => openModal(null));
    $('course-modal-close').addEventListener('click', () => toggleModal(false));
    $('course-modal-cancel').addEventListener('click', () => toggleModal(false));
    onSubmit('course-form', saveCourse);

    setUser(null);
    try {
      setUser((await api.getCurrentUser()).user);
    } catch (err) { fail(err); }
  });
})();