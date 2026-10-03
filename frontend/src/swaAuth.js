export const SWA_LOGIN_URL = '/.auth/login/aad?post_login_redirect_uri=/';
export const SWA_LOGOUT_URL = '/.auth/logout?post_logout_redirect_uri=/';

/** The person's name from Static Web Apps' `/.auth/me` answer (the API only receives their email). */
export function nameFromPrincipal(payload) {
  return payload?.clientPrincipal?.claims?.find(claim => claim.typ === 'name')?.val?.trim() ?? '';
}
