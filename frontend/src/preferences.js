import { parsePage, parsePageSize } from './pagination.js';

/** Page, page size and verified-only for the runner: explicit URL values win over saved defaults. */
export function runnerSettings(searchParams, preferences) {
  const verified = searchParams.get('verified');
  return {
    page: parsePage(searchParams.get('page')),
    pageSize: parsePageSize(searchParams.get('size'), preferences.page_size),
    isVerifiedOnly: verified === null ? preferences.verified_only : verified === '1',
  };
}

/** The runner URL for a settings change; values equal to the saved defaults are left out of the URL where the defaults apply. */
export function runnerQuery({ page, size, filters, verifiedOnly, retired, random }, preferences) {
  const params = new URLSearchParams({ page, size });
  if (random) params.set('random', random);
  for (const [key, values] of Object.entries(filters)) for (const value of values) params.append(key, value);
  if (verifiedOnly !== preferences.verified_only) params.set('verified', verifiedOnly ? '1' : '0');
  if (retired !== 'hide') params.set('retired', retired);
  return params;
}

export const parseRetired = text => (text === 'show' || text === 'only' ? text : 'hide');
