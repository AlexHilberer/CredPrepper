function normalize(text) {
  return text
    .toLowerCase()
    .normalize('NFKD')
    .replace(/[^a-z0-9]+/g, ' ')
    .trim();
}

const compact = text => normalize(text).replaceAll(' ', '');

export function matchesSearch(query, text) {
  const words = normalize(query).split(' ').filter(Boolean);
  const haystack = normalize(text);
  const compactHaystack = haystack.replaceAll(' ', '');
  return words.every(word => haystack.includes(word) || compactHaystack.includes(word));
}

export function searchExams(exams, query) {
  const compactQuery = compact(query);
  const matches = exams.filter(exam => matchesSearch(query, `${exam.code} ${exam.title} ${exam.provider_name ?? ''}`));
  const isCodeMatch = exam => compactQuery && compact(exam.code).startsWith(compactQuery);
  return [...matches].sort((a, b) => Number(isCodeMatch(b)) - Number(isCodeMatch(a)));
}
