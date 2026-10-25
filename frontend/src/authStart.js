/** Only a 401 or 403 from `/api/auth/me/` means nobody is signed in; anything else is a server problem. */
export function currentUserOrNull(failure) {
  if (failure?.status === 401 || failure?.status === 403) return null;
  throw failure;
}
