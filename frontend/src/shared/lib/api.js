import { isSessionExpired, failureOf, readJson } from './apiErrors.js';
import { createCache, invalidates, isCacheable } from './requestCache.js';

export const AUTH_EXPIRED_EVENT = 'auth:expired';
const cache = createCache();

function csrfToken() {
  return (
    document.cookie
      .split('; ')
      .find(cookie => cookie.startsWith('csrftoken='))
      ?.split('=')[1] ?? ''
  );
}

/** The header that says which version of a question the person saw, so a save of a newer one is refused. */
const seen = version => (version ? { 'If-Match': version } : {});

async function request(path, { method = 'GET', body, headers: extraHeaders = {} } = {}) {
  const isCached = method === 'GET' && isCacheable(path);
  const cached = isCached ? cache.get(path) : undefined;
  if (cached !== undefined) return cached;
  const generation = cache.generation();
  const isForm = body instanceof FormData;
  const isBinary = body instanceof Blob;
  const contentType = isForm ? {} : { 'Content-Type': isBinary ? 'application/octet-stream' : 'application/json' };
  const headers =
    method === 'GET'
      ? {}
      : { 'X-CSRFToken': csrfToken(), 'X-Requested-With': 'CertPrepper', ...contentType, ...extraHeaders };
  const isWrite = invalidates(path, method);
  let response;
  try {
    response = await fetch(path, {
      method,
      headers,
      body: body === undefined || isForm || isBinary ? body : JSON.stringify(body),
    });
  } catch (networkError) {
    if (isWrite) cache.clear();
    throw new Error('The server could not be reached. Check your connection and try again.', { cause: networkError });
  }
  const data = response.status === 204 ? null : await readJson(response);
  if (isWrite) cache.clear();
  if (!response.ok) {
    if (!path.startsWith('/api/auth/') && isSessionExpired(response.status, data?.detail))
      window.dispatchEvent(new Event(AUTH_EXPIRED_EVENT));
    throw failureOf(response, data, path);
  }
  if (data === null && response.status !== 204) throw new Error(`The server sent an unreadable answer: ${path}`);
  if (isCached) cache.set(path, data, generation);
  return data;
}

export const api = {
  /** Drops cached reads; a check that finished may have changed questions on its own. */
  forgetReads: () => cache.clear(),
  authConfig: () => request('/api/auth/config/'),
  csrf: () => request('/api/auth/csrf/'),
  me: () => request('/api/auth/me/'),
  badges: () => request('/api/auth/badges/'),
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
  deleteUser: id => request(`/api/users/${id}/`, { method: 'DELETE' }),
  updateUser: (id, body) => request(`/api/users/${id}/`, { method: 'PATCH', body }),
  allExams: () => request('/api/exams/'),
  exams: providerSlug => request(`/api/providers/${providerSlug}/exams/`),
  question: id => request(`/api/questions/${id}/`),
  updateQuestion: (id, body, version) =>
    request(`/api/questions/${id}/`, { method: 'PATCH', body, headers: seen(version) }),
  deleteQuestion: (id, version) => request(`/api/questions/${id}/`, { method: 'DELETE', headers: seen(version) }),
  acceptProblem: (questionId, problem, accepted, version) =>
    request(`/api/questions/${questionId}/accept/`, {
      method: 'POST',
      body: { problem, accepted },
      headers: seen(version),
    }),
  verifyQuestion: (id, version) => request(`/api/questions/${id}/verify/`, { method: 'POST', headers: seen(version) }),
  restoreQuestion: (id, version) =>
    request(`/api/questions/${id}/restore/`, { method: 'POST', headers: seen(version) }),
  questionCheck: id => request(`/api/questions/${id}/check/`),
  checkQuestion: id => request(`/api/questions/${id}/check/`, { method: 'POST' }),
  examChecks: examSlug => request(`/api/exams/${examSlug}/checks/`),
  checkQuestions: ({ exam, q, show, page }) =>
    request(
      `/api/checks/questions/?${new URLSearchParams({ show, page, ...(exam ? { exam } : {}), ...(q ? { q } : {}) })}`,
    ),
  checkSelected: ids => request('/api/checks/selected/', { method: 'POST', body: { questions: ids } }),
  checkProgress: (ids, since) =>
    request(`/api/checks/selected/?${new URLSearchParams({ since, questions: ids.join(',') })}`),
  deleteExam: examSlug => request(`/api/exams/${examSlug}/`, { method: 'DELETE' }),
  updateExam: (examSlug, body) => request(`/api/exams/${examSlug}/`, { method: 'PATCH', body }),
  review: ({ kind, exam, problem, state, page }) =>
    request(
      '/api/review/?' +
        new URLSearchParams({
          kind,
          page,
          page_size: 10,
          ...(exam ? { exam } : {}),
          ...(problem ? { problem } : {}),
          ...(state ? { state } : {}),
        }),
    ),
  similarQuestions: (examSlug, body) => request(`/api/exams/${examSlug}/questions/similar/`, { method: 'POST', body }),
  submitQuestion: (examSlug, body) => request(`/api/exams/${examSlug}/questions/`, { method: 'POST', body }),
  helperTurn: (examSlug, body) =>
    request(examSlug ? `/api/exams/${examSlug}/helper/turn/` : '/api/helper/turn/', { method: 'POST', body }),
  uploadImage: (file, cropOf = null) => {
    const form = new FormData();
    form.append('image', file);
    if (cropOf) {
      form.append('original', cropOf.original);
      form.append('box', cropOf.box.map(Math.round).join(','));
    }
    return request('/api/uploads/', { method: 'POST', body: form });
  },
  cropSource: url => request(`/api/crop-source/?url=${encodeURIComponent(url)}`),
  deletedItems: () => request('/api/admin/deleted/'),
  deletedQuestion: id => request(`/api/admin/deleted/questions/${id}/`),
  restoreDeleted: (kind, id) => request('/api/admin/deleted/restore/', { method: 'POST', body: { kind, id } }),
  purgeDeleted: (kind, id) => request('/api/admin/deleted/purge/', { method: 'POST', body: { kind, id } }),
  examAreas: examSlug => request(`/api/exams/${examSlug}/areas/`),
  saveAreas: (examSlug, body) => request(`/api/exams/${examSlug}/areas/`, { method: 'PUT', body }),
  setQuestionArea: (examSlug, number, areaId) =>
    request(`/api/exams/${examSlug}/questions/area/`, { method: 'POST', body: { number, area_id: areaId } }),
  progress: (examSlug, { size, verifiedOnly }) =>
    request(`/api/exams/${examSlug}/progress/?size=${size}${verifiedOnly ? '&verified_only=1' : ''}`),
  saveProgress: (examSlug, number, result, response) =>
    request(`/api/exams/${examSlug}/progress/`, {
      method: 'PUT',
      body: { number, correct: result.correct, total: result.total, ...(response === undefined ? {} : { response }) },
    }),
  progressAnswers: examSlug => request(`/api/exams/${examSlug}/progress/answers/`),
  voiceTurn: body => request('/api/voice/turn/', { method: 'POST', body }),
  assistants: () => request('/api/auth/assistants/'),
  disconnectAssistant: id => request(`/api/auth/assistants/${encodeURIComponent(id)}/`, { method: 'DELETE' }),
  resetProgress: examSlug => request(`/api/exams/${examSlug}/progress/`, { method: 'DELETE' }),
  startExam: (examSlug, body) => request(`/api/exams/${examSlug}/exam/`, { method: 'POST', body }),
  attempts: examSlug => request(`/api/exams/${examSlug}/attempts/`),
  saveAttempt: (examSlug, body) => request(`/api/exams/${examSlug}/attempts/`, { method: 'POST', body }),
  deleteAttempt: (examSlug, attemptId) =>
    request(`/api/exams/${examSlug}/attempts/${attemptId}/`, { method: 'DELETE' }),
  clearAttempts: examSlug => request(`/api/exams/${examSlug}/attempts/`, { method: 'DELETE' }),
  exportList: (examSlug, { unverified = false } = {}) =>
    request(`/api/exams/${examSlug}/exports/${unverified ? '?unverified=1' : ''}`),
  buildExport: (examSlug, key) => request(`/api/exams/${examSlug}/exports/`, { method: 'POST', body: { key } }),
  adminExports: () => request('/api/admin/exports/'),
  refreshExports: body => request('/api/admin/exports/refresh/', { method: 'POST', body }),
  exam: (examSlug, { verifiedOnly = false } = {}) =>
    request(`/api/exams/${examSlug}/${verifiedOnly ? '?verified_only=1' : ''}`),
  questions: (examSlug, page, pageSize, filters, verifiedOnly, retired = 'hide', seed = '') => {
    const params = new URLSearchParams({ page, page_size: pageSize });
    if (verifiedOnly) params.set('verified_only', '1');
    for (const area of filters.area) params.append('area', area);
    for (const context of filters.context) params.append('context', context);
    if (retired && retired !== 'hide') params.set('retired', retired);
    if (seed) params.set('seed', seed);
    return request(`/api/exams/${examSlug}/questions/?${params}`);
  },
  searchQuestions: (examSlug, { text = '', page = 1, pageSize = 10 } = {}) => {
    const params = new URLSearchParams({ page, page_size: pageSize, retired: 'show' });
    if (text.trim()) params.set('q', text.trim());
    return request(`/api/exams/${examSlug}/questions/?${params}`);
  },
  flagQuestion: (id, body) => request(`/api/questions/${id}/flags/`, { method: 'POST', body }),
  myFlags: ({ exam } = {}) => request(`/api/flags/mine/${exam ? `?exam=${exam}` : ''}`),
  flagsSeen: () => request('/api/flags/seen/', { method: 'POST' }),
  withdrawFlag: (exam, id) => request(`/api/flags/${exam}/${id}/`, { method: 'DELETE' }),
  resolveFlag: (exam, id, body) => request(`/api/flags/${exam}/${id}/resolve/`, { method: 'POST', body }),
  reviewFlags: ({ exam } = {}) => request(`/api/review/flags/${exam ? `?exam=${exam}` : ''}`),
  retireQuestion: (id, retired, reason = '', version) =>
    request(`/api/questions/${id}/retire/`, { method: 'POST', body: { retired, reason }, headers: seen(version) }),
  imports: () => request('/api/imports/'),
  importJob: id => request(`/api/imports/${id}/`),
  createImport: (filename, size) => request('/api/imports/', { method: 'POST', body: { filename, size } }),
  sendImportPiece: (id, index, piece) => request(`/api/imports/${id}/pieces/${index}/`, { method: 'PUT', body: piece }),
  completeImport: (id, pieces) => request(`/api/imports/${id}/complete/`, { method: 'POST', body: { pieces } }),
  startImport: (id, body) => request(`/api/imports/${id}/start/`, { method: 'POST', body }),
  importItems: (id, { filter, page, pageSize = 10, type = '', q = '' }) =>
    request(
      `/api/imports/${id}/items/?` +
        new URLSearchParams({ filter, page, page_size: pageSize, ...(type ? { type } : {}), ...(q ? { q } : {}) }),
    ),
  editImportItem: (id, index, body) => request(`/api/imports/${id}/items/${index}/`, { method: 'PATCH', body }),
  decideImportItem: (id, index, decision) =>
    request(`/api/imports/${id}/items/${index}/decision/`, { method: 'POST', body: { decision } }),
  bulkImport: (id, action) => request(`/api/imports/${id}/bulk/`, { method: 'POST', body: { action } }),
  updateImportExam: (id, body) => request(`/api/imports/${id}/exam/`, { method: 'PATCH', body }),
  activity: ({ kinds, limit }) =>
    request(`/api/admin/activity/?${new URLSearchParams({ kind: kinds.join(','), limit })}`),
  examPanels: slug => request(`/api/exams/${slug}/panels/`),
  updatePanel: (slug, id, body) => request(`/api/exams/${slug}/panels/${id}/`, { method: 'PATCH', body }),
  retryImport: id => request(`/api/imports/${id}/retry/`, { method: 'POST' }),
  commitImport: id => request(`/api/imports/${id}/commit/`, { method: 'POST' }),
  deleteImport: id => request(`/api/imports/${id}/`, { method: 'DELETE' }),
};
