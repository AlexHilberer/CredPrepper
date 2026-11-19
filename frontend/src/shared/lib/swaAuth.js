export const SWA_LOGIN_URL = '/.auth/login/aad?post_login_redirect_uri=/';
export const SWA_LOGOUT_URL = '/.auth/logout?post_logout_redirect_uri=/';

/** The person's name from Static Web Apps' `/.auth/me` answer (the API only receives their email). */
export function nameFromPrincipal(payload) {
  return payload?.clientPrincipal?.claims?.find(claim => claim.typ === 'name')?.val?.trim() ?? '';
}

const UNKNOWN = { state: 'unknown', name: '' };

/**
 * Who Static Web Apps says is signed in, asked of the platform itself, which answers at once without waking the API:
 * `signed-out` when it knows nobody is, `signed-in` with the person's name, `unknown` when this is not Static Web Apps
 * (local development) or it does not answer within `timeoutMs`.
 */
export async function readEdgeSignIn(ask = fetch, timeoutMs = 3000) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await ask('/.auth/me', { signal: controller.signal });
    if (!response.ok) return UNKNOWN;
    const payload = await response.json();
    if (!payload || typeof payload !== 'object' || !('clientPrincipal' in payload)) return UNKNOWN;
    return payload.clientPrincipal
      ? { state: 'signed-in', name: nameFromPrincipal(payload) }
      : { state: 'signed-out', name: '' };
  } catch {
    return UNKNOWN;
  } finally {
    clearTimeout(timer);
  }
}
