import { createCache, invalidates, isCacheable } from './requestCache.js';

export const AUTH_EXPIRED_EVENT = 'auth:expired';
const cache = createCache();

function csrfToken() {
  return document.cookie.split('; ').find(cookie => cookie.startsWith('csrftoken='))?.split('=')[1] ?? '';
}

/** Flatten DRF errors ({field: [message]}) into {field: message}. */
function fieldErrors(data) {
  if (!data || typeof data !== 'object' || data.detail) return null;
  return Object.fromEntries(Object.entries(data).map(([field, messages]) => [field, [messages].flat()[0]]));
}

async function request(path, { method = 'GET', body } = {}) {
  const cached = method === 'GET' && isCacheable(path) ? cache.get(path) : undefined;
  if (cached !== undefined) return cached;
  const isForm = body instanceof FormData;
  const headers = method === 'GET' ? {} : { 'X-CSRFToken': csrfToken(), 'X-Requested-With': 'CertPrepper', ...(isForm ? {} : { 'Content-Type': 'application/json' }) };
  const response = await fetch(path, { method, headers, body: body === undefined || isForm ? body : JSON.stringify(body) });
  if (response.status === 403 && !path.startsWith('/api/auth/')) window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
  if (!response.ok) {
    const data = response.headers.get('Content-Type')?.includes('json') ? await response.json() : null;
    const fields = fieldErrors(data);
    const error = new Error(data?.detail ?? (fields ? Object.values(fields)[0] : null) ?? `Request failed (${response.status}): ${path}`);
    error.fields = fields;
    throw error;
  }
  if (invalidates(path, method)) cache.clear();
  const data = response.status === 204 ? null : await response.json();
  if (method === 'GET' && isCacheable(path)) cache.set(path, data);
  return data;
}

export const api = {
  authConfig: () => request('/api/auth/config/'),
  csrf: () => request('/api/auth/csrf/'),
  me: () => request('/api/auth/me/'),
  login: (username, password) => request('/api/auth/login/', { method: 'POST', body: { username, password } }),
  logout: () => request('/api/auth/logout/', { method: 'POST' }),
  updateProfile: displayName => request('/api/auth/profile/', { method: 'PATCH', body: { display_name: displayName } }),
  updatePreferences: changes => request('/api/auth/preferences/', { method: 'PATCH', body: changes }),
  providers: () => request('/api/providers/'),
  createProvider: form => request('/api/providers/', { method: 'POST', body: form }),
  updateProviderLevels: (slug, levels) => request(`/api/providers/${slug}/`, { method: 'PATCH', body: { levels } }),
  deleteProvider: slug => request(`/api/providers/${slug}/`, { method: 'DELETE' }),
  createExam: body => request('/api/exams/', { method: 'POST', body }),
  users: () => request('/api/users/'),
  stats: () => request('/api/admin/stats/'),
  updateUser: (id, body) => request(`/api/users/${id}/`, { method: 'PATCH', body }),
  allExams: () => request('/api/exams/'),
  exams: providerSlug => request(`/api/providers/${providerSlug}/exams/`),
  question: id => request(`/api/questions/${id}/`),
  updateQuestion: (id, body) => request(`/api/questions/${id}/`, { method: 'PATCH', body }),
  deleteQuestion: id => request(`/api/questions/${id}/`, { method: 'DELETE' }),
  acceptProblem: (questionId, problem, accepted) => request(`/api/questions/${questionId}/accept/`, { method: 'POST', body: { problem, accepted } }),
  verifyQuestion: id => request(`/api/questions/${id}/verify/`, { method: 'POST' }),
  deleteExam: examSlug => request(`/api/exams/${examSlug}/`, { method: 'DELETE' }),
  updateExam: (examSlug, body) => request(`/api/exams/${examSlug}/`, { method: 'PATCH', body }),
  review: ({ kind, exam, problem, page }) => request(`/api/review/?${new URLSearchParams({ kind, page, page_size: 10, ...(exam ? { exam } : {}), ...(problem ? { problem } : {}) })}`),
  submitQuestion: (examSlug, body) => request(`/api/exams/${examSlug}/questions/`, { method: 'POST', body }),
  uploadImage: file => {
    const form = new FormData();
    form.append('image', file);
    return request('/api/uploads/', { method: 'POST', body: form });
  },
  deletedItems: () => request('/api/admin/deleted/'),
  deletedQuestion: id => request(`/api/admin/deleted/questions/${id}/`),
  restoreDeleted: (kind, id) => request('/api/admin/deleted/restore/', { method: 'POST', body: { kind, id } }),
  purgeDeleted: (kind, id) => request('/api/admin/deleted/purge/', { method: 'POST', body: { kind, id } }),
  adminProblems: ({ exam, problem, state, page }) => request(`/api/admin/problems/?${new URLSearchParams({ page, page_size: 10, state, ...(exam ? { exam } : {}), ...(problem ? { problem } : {}) })}`),
  examAreas: examSlug => request(`/api/exams/${examSlug}/areas/`),
  saveAreas: (examSlug, body) => request(`/api/exams/${examSlug}/areas/`, { method: 'PUT', body }),
  setQuestionArea: (examSlug, number, areaId) => request(`/api/exams/${examSlug}/questions/area/`, { method: 'POST', body: { number, area_id: areaId } }),
  progress: (examSlug, { size, verifiedOnly }) => request(`/api/exams/${examSlug}/progress/?size=${size}${verifiedOnly ? '&verified_only=1' : ''}`),
  saveProgress: (examSlug, number, result) => request(`/api/exams/${examSlug}/progress/`, { method: 'PUT', body: { number, correct: result.correct, total: result.total } }),
  resetProgress: examSlug => request(`/api/exams/${examSlug}/progress/`, { method: 'DELETE' }),
  startExam: (examSlug, body) => request(`/api/exams/${examSlug}/exam/`, { method: 'POST', body }),
  attempts: examSlug => request(`/api/exams/${examSlug}/attempts/`),
  saveAttempt: (examSlug, body) => request(`/api/exams/${examSlug}/attempts/`, { method: 'POST', body }),
  deleteAttempt: (examSlug, attemptId) => request(`/api/exams/${examSlug}/attempts/${attemptId}/`, { method: 'DELETE' }),
  clearAttempts: examSlug => request(`/api/exams/${examSlug}/attempts/`, { method: 'DELETE' }),
  exportList: (examSlug, { unverified = false } = {}) => request(`/api/exams/${examSlug}/exports/${unverified ? '?unverified=1' : ''}`),
  buildExport: (examSlug, key) => request(`/api/exams/${examSlug}/exports/`, { method: 'POST', body: { key } }),
  rebuildExports: examSlug => request(`/api/exams/${examSlug}/exports/refresh/`, { method: 'POST' }),
  adminExports: () => request('/api/admin/exports/'),
  refreshExports: body => request('/api/admin/exports/refresh/', { method: 'POST', body }),
  exam: (examSlug, { verifiedOnly = false } = {}) => request(`/api/exams/${examSlug}/${verifiedOnly ? '?verified_only=1' : ''}`),
  questions: (examSlug, page, pageSize, filters, verifiedOnly, retired = 'hide') => {
    const params = new URLSearchParams({ page, page_size: pageSize });
    if (verifiedOnly) params.set('verified_only', '1');
    for (const area of filters.area) params.append('area', area);
    for (const context of filters.context) params.append('context', context);
    for (const type of filters.type ?? []) params.append('type', type);
    if (retired && retired !== 'hide') params.set('retired', retired);
    return request(`/api/exams/${examSlug}/questions/?${params}`);
  },
  flagQuestion: (id, body) => request(`/api/questions/${id}/flags/`, { method: 'POST', body }),
  myFlags: ({ exam } = {}) => request(`/api/flags/mine/${exam ? `?exam=${exam}` : ''}`),
  flagsSeen: () => request('/api/flags/seen/', { method: 'POST' }),
  withdrawFlag: (exam, id) => request(`/api/flags/${exam}/${id}/`, { method: 'DELETE' }),
  resolveFlag: (exam, id, body) => request(`/api/flags/${exam}/${id}/resolve/`, { method: 'POST', body }),
  reviewFlags: ({ exam } = {}) => request(`/api/review/flags/${exam ? `?exam=${exam}` : ''}`),
  retireQuestion: (id, retired, reason = '') => request(`/api/questions/${id}/retire/`, { method: 'POST', body: { retired, reason } }),
};
