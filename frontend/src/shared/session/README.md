# session

## Purpose

The two React context providers of the app: who is signed in (`AuthProvider`) and which banners are showing (`NotifyProvider`).

## Where it fits

Part of `shared/`, so it imports only from `shared/` (`lib/` and itself). `main.jsx` mounts both providers; everything below reads them with `useAuth()` and `useNotify()`. `app/Banners.jsx` draws what `NotifyProvider` holds.

## Files

| File | What it does |
|------|--------------|
| `auth.jsx` | `AuthProvider` and `useAuth`: the signed-in user, badge counts, sign-in method and the actions around them. |
| `sessionStart.js` | `startSession`: the first calls of a visit, all at once (method, person, counts, CSRF), with the wake-up retries; tested with a fake API. |
| `rememberedMode.js` | The sign-in method this browser saw last, in `localStorage` (a deploy constant, not secret). |
| `bootData.js` | `prefetchStartData` and `useStartDataReady`: the providers and exams of the start page, asked once while the person is being signed in. |
| `badges.js` | `readBadges`: the review and unseen-flag counts, taken from the badges answer, else from the user object (there is a test next to it). |
| `useBadges.js` | Hook that reads those counts from the session through `readBadges`; used by the user menu and the start page. |
| `notify.jsx` | `NotifyProvider` and `useNotify`: the list of banners with `show`, `dismiss` and `newId`. |

## How it works

`AuthProvider` first asks Static Web Apps itself (`/.auth/me`, answered by the platform at once, without waking the API; `lib/swaAuth.js` `readEdgeSignIn`). If it says nobody is signed in, the person gets the Entra sign-in straight away: no loading screen and no call to the API. Otherwise (signed in, or not Static Web Apps, as in local development) `showsLoader` becomes true and `sessionStart.js` makes the first calls **at once**:

1. `/api/auth/config/` (skipped when this browser remembers the sign-in method in `localStorage` key `certprepper-auth-mode`, see `rememberedMode.js`; a changed method replaces the remembered one);
2. `/api/auth/me/`; only a 401 or 403 counts as "nobody signed in" (`lib/authStart.js`), any other failure is asked again for up to 60 seconds, every 3 seconds, so a Function that is waking up is waited for instead of guessed at;
3. `/api/auth/badges/`;
4. the CSRF cookie, unless the mode is `swa`;
5. in `swa` mode, the name from `/.auth/me` is saved with `PATCH /api/auth/profile/` when it differs.

`bootData.js` starts the start page's own reads (providers, exams) in the same moment (`useStartDataReady`), so `App` can keep the loading screen until the start page can be shown complete.

`user` is `undefined` while loading, `null` when signed out and an object when signed in. The value also exposes `isSettled` (the user is known), `showsLoader` (the loading screen may show), `badges` (loaded together with the user), `authMode`, `retry`, `login`, `logout` (in `swa` mode this navigates to the Static Web Apps sign-out URL), `savePreferences` and `refreshUser` (reloads the user and the badges). The `auth:expired` window event fired by `lib/api.js` signs the person out locally, which shows the login page.

`NotifyProvider` keeps banners in a reducer (`lib/notifications.js`: `showBanner` replaces a banner with the same id in place, so a "taking longer" notice turns into the result). A success banner removes itself after six seconds; the other tones stay until dismissed. `show` returns the banner id. `useNotify` falls back to a no-op object outside the provider.

## Tests

The logic lives in `lib/` (`notifications.test.js`, `authStart.test.js`) and is tested there. Run `docker compose exec frontend npm test`.
