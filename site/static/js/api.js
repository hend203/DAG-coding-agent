/**
 * NTI Web Platform - API Client Utility
 * Provides client-side communication helpers, CSRF token management,
 * and service methods for Auth, Courses, and Enrollments.
 */

(function () {
  'use strict';

  let cachedCsrfToken = '';

  /**
   * Retrieve or initialize CSRF token from DOM meta tag or API endpoint.
   */
  async function fetchCsrfToken() {
    const metaTag = document.querySelector('meta[name="csrf-token"]');
    if (metaTag && metaTag.content) {
      cachedCsrfToken = metaTag.content;
    }

    try {
      const response = await fetch('/api/csrf-token', {
        method: 'GET',
        headers: {
          'Accept': 'application/json'
        },
        credentials: 'same-origin'
      });

      if (response.ok) {
        const data = await response.json();
        if (data.success && data.csrf_token) {
          cachedCsrfToken = data.csrf_token;
          if (metaTag) {
            metaTag.content = cachedCsrfToken;
          }
        }
      }
    } catch (err) {
      console.warn('Failed to retrieve CSRF token:', err);
    }

    return cachedCsrfToken;
  }

  /**
   * Generic API fetch wrapper handling JSON serialization, automatic CSRF headers,
   * same-origin credentials, and Arabic error parsing.
   */
  async function apiFetch(url, options = {}) {
    const method = (options.method || 'GET').toUpperCase();
    const headers = Object.assign({}, options.headers || {});

    // Inject CSRF token for mutating requests
    if (!['GET', 'HEAD', 'OPTIONS'].includes(method)) {
      if (!cachedCsrfToken) {
        await fetchCsrfToken();
      }
      if (cachedCsrfToken) {
        headers['X-CSRF-Token'] = cachedCsrfToken;
      }
    }

    let body = options.body;
    if (body && typeof body === 'object' && !(body instanceof FormData)) {
      headers['Content-Type'] = 'application/json';
      body = JSON.stringify(body);
    }

    const fetchConfig = {
      method: method,
      headers: headers,
      credentials: 'same-origin',
      ...options,
      body: body
    };

    let response;
    try {
      response = await fetch(url, fetchConfig);
    } catch (err) {
      throw new Error('تعذر الاتصال بالخادم. يرجى التحقق من الاتصال بالإنترنت.');
    }

    let data;
    try {
      data = await response.json();
    } catch (err) {
      throw new Error('استجابة الخادم غير صالحة.');
    }

    // Refresh cached CSRF token if server issued a new token
    if (data && data.csrf_token) {
      cachedCsrfToken = data.csrf_token;
      const metaTag = document.querySelector('meta[name="csrf-token"]');
      if (metaTag) {
        metaTag.content = cachedCsrfToken;
      }
    }

    if (!response.ok || (data && data.success === false)) {
      const errorMsg = (data && data.error) ? data.error : `حدث خطأ في تنفيذ الطلب (${response.status})`;
      const error = new Error(errorMsg);
      error.status = response.status;
      error.data = data;
      throw error;
    }

    return data;
  }

  const NTIApi = {
    fetchCsrfToken,

    // Authentication Service Methods
    async login(email, password) {
      return await apiFetch('/api/auth/login', {
        method: 'POST',
        body: { email, password }
      });
    },

    async register(fullName, email, password) {
      return await apiFetch('/api/auth/register', {
        method: 'POST',
        body: { full_name: fullName, email, password }
      });
    },

    async logout() {
      return await apiFetch('/api/auth/logout', {
        method: 'POST'
      });
    },

    async getCurrentUser() {
      return await apiFetch('/api/auth/me', {
        method: 'GET'
      });
    },

    // Course Management Service Methods
    async fetchCourses(q = '', category = '') {
      const params = new URLSearchParams();
      if (q) params.append('q', q);
      if (category) params.append('category', category);
      const queryStr = params.toString() ? `?${params.toString()}` : '';
      return await apiFetch(`/api/courses${queryStr}`, {
        method: 'GET'
      });
    },

    async fetchCourseById(id) {
      return await apiFetch(`/api/courses/${encodeURIComponent(id)}`, {
        method: 'GET'
      });
    },

    async createCourse(courseData) {
      return await apiFetch('/api/admin/courses', {
        method: 'POST',
        body: courseData
      });
    },

    async updateCourse(id, courseData) {
      return await apiFetch(`/api/admin/courses/${encodeURIComponent(id)}`, {
        method: 'PUT',
        body: courseData
      });
    },

    async deleteCourse(id) {
      return await apiFetch(`/api/admin/courses/${encodeURIComponent(id)}`, {
        method: 'DELETE'
      });
    },

    // Enrollment Service Methods
    async enrollCourse(courseId) {
      return await apiFetch('/api/enrollments', {
        method: 'POST',
        body: { course_id: courseId }
      });
    },

    async fetchMyEnrollments() {
      return await apiFetch('/api/enrollments/my', {
        method: 'GET'
      });
    },

    async fetchAdminEnrollments() {
      return await apiFetch('/api/admin/enrollments', {
        method: 'GET'
      });
    }
  };

  // Expose API module globally
  window.NTIApi = NTIApi;

  // Fetch initial CSRF token upon document ready
  document.addEventListener('DOMContentLoaded', () => {
    fetchCsrfToken();
  });
})();
