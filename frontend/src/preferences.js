/** Page, page size and verified-only for the runner: explicit URL values win over saved defaults. */
export function runnerSettings(searchParams, preferences) {
  const verified = searchParams.get('verified');
  return {
    page: Number(searchParams.get('page')) || 1,
    pageSize: Number(searchParams.get('size')) || preferences.page_size,
    isVerifiedOnly: verified === null ? preferences.verified_only : verified === '1',
  };
}
