import { api as defaultApi } from '../../shared/lib/api.js';

const PAGE_SIZE = 50;

/**
 * Every question of an exam that matches `filters` (the keys of `FILTER_KEYS`), page after page, for screens that
 * work on the whole set at once (index cards, statistics). `api` can be replaced in tests.
 */
export async function loadAllQuestions(examSlug, filters, { verifiedOnly = true, api = defaultApi } = {}) {
  const questions = [];
  for (let page = 1; ; page += 1) {
    const answer = await api.questions(examSlug, page, PAGE_SIZE, filters, verifiedOnly);
    questions.push(...answer.results);
    if (!answer.next || answer.results.length === 0) return questions;
  }
}
