/** Tags with their question counts, most used first. */
export const tagCounts = study =>
  Object.entries(study.tags)
    .map(([name, numbers]) => ({ name, count: numbers.length }))
    .sort((a, b) => b.count - a.count || a.name.localeCompare(b.name));
