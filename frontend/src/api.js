export const AUTH_EXPIRED_EVENT = 'auth:expired';

function csrfToken() {
  return document.cookie.split('; ').find(cookie => cookie.startsWith('csrftoken='))?.split('=')[1] ?? '';
}

async function request(path, { method = 'GET', body } = {}) {
  const response = await fetch(path, {
    method,
    headers: method === 'GET' ? {} : { 'Content-Type': 'application/json', 'X-CSRFToken': csrfToken() },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (response.status === 403 && !path.startsWith('/api/auth/')) window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
  if (!response.ok) {
    const detail = response.headers.get('Content-Type')?.includes('json') ? (await response.json()).detail : null;
    throw new Error(detail ?? `Request failed (${response.status}): ${path}`);
  }
  return response.status === 204 ? null : response.json();
}

export const api = {
  csrf: () => request('/api/auth/csrf/'),
  me: () => request('/api/auth/me/'),
  login: (username, password) => request('/api/auth/login/', { method: 'POST', body: { username, password } }),
  logout: () => request('/api/auth/logout/', { method: 'POST' }),
  providers: () => request('/api/providers/'),
  allExams: () => request('/api/exams/'),
  exams: providerSlug => request(`/api/providers/${providerSlug}/exams/`),
  exam: (examSlug, { verifiedOnly = false } = {}) => request(`/api/exams/${examSlug}/${verifiedOnly ? '?verified_only=1' : ''}`),
  questions: (examSlug, page, pageSize, filters, verifiedOnly) => {
    const params = new URLSearchParams({ page, page_size: pageSize });
    if (verifiedOnly) params.set('verified_only', '1');
    for (const area of filters.area) params.append('area', area);
    for (const context of filters.context) params.append('context', context);
    return request(`/api/exams/${examSlug}/questions/?${params}`);
  },
};
