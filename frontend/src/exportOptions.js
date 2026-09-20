export const DEFAULT_EXPORT = { solutions: false, explanations: true, unverified: false, area: [], context: [], type: [], order: 'area' };

export function exportUrl(providerSlug, examSlug, options) {
  const params = new URLSearchParams({
    solutions: options.solutions ? '1' : '0',
    explanations: options.explanations ? '1' : '0',
    unverified: options.unverified ? '1' : '0',
    order: options.order,
  });
  for (const key of ['area', 'context', 'type']) for (const value of options[key]) params.append(key, value);
  if (options.order === 'random' && options.seed) params.set('seed', String(options.seed));
  return `/export/${providerSlug}/${examSlug}.pdf?${params}`;
}

export function filenameFrom(contentDisposition, fallback) {
  return /filename="([^"]+)"/.exec(contentDisposition ?? '')?.[1] ?? fallback;
}
