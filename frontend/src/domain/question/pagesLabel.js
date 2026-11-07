/** "p. 12", "pp. 12–14" or "pp. 4, 7–8": the PDF pages a candidate was read from, runs of neighbouring pages joined. */
export function pagesLabel(pages = []) {
  const sorted = [...new Set(pages)].sort((a, b) => a - b);
  if (sorted.length === 0) return '';
  const runs = [];
  for (const page of sorted) {
    const last = runs[runs.length - 1];
    if (last && page === last[1] + 1) last[1] = page;
    else runs.push([page, page]);
  }
  const text = runs.map(([first, last]) => (first === last ? String(first) : `${first}–${last}`)).join(', ');
  return `${sorted.length === 1 ? 'p.' : 'pp.'} ${text}`;
}
