async function getJson(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`Request failed (${response.status}): ${path}`);
  return response.json();
}

export const api = {
  providers: () => getJson('/api/providers/'),
  allExams: () => getJson('/api/exams/'),
  exams: providerSlug => getJson(`/api/providers/${providerSlug}/exams/`),
  exam: examSlug => getJson(`/api/exams/${examSlug}/`),
  questions: (examSlug, page, pageSize, filters) => {
    const params = new URLSearchParams({ page, page_size: pageSize });
    for (const topic of filters.topic) params.append('topic', topic);
    for (const context of filters.context) params.append('context', context);
    return getJson(`/api/exams/${examSlug}/questions/?${params}`);
  },
};
