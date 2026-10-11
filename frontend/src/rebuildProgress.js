/** Exams that still have work for a rebuild: everything, or only PDFs that are outdated, missing or failed. */
export function examsToQueue(rows, mode, onlySlug = null) {
  const needsWork = exam => exam.variants.some(variant => ['outdated', 'missing', 'failed'].includes(variant.state));
  return rows.filter(exam => (onlySlug ? exam.slug === onlySlug : mode === 'all' || needsWork(exam))).map(exam => exam.slug);
}

/** How far a rebuild is: `queued` PDFs were queued this session, `building` of them are still waiting or running. */
export function rebuildProgress(queued, building) {
  const total = Math.max(queued, building);
  const done = total - building;
  return { total, done, percent: total ? Math.round((done / total) * 100) : 0, isRunning: building > 0 };
}
