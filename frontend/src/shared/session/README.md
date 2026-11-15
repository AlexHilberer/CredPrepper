# session

## Purpose

The two React context providers of the app: who is signed in (`AuthProvider`) and which banners are showing (`NotifyProvider`).

## Where it fits

Part of `shared/`, so it imports only from `shared/` (`lib/` and itself). `main.jsx` mounts both providers; everything below reads them with `useAuth()` and `useNotify()`. `app/Banners.jsx` draws what `NotifyProvider` holds.

## Files

| File | What it does |
|------|--------------|
| `auth.jsx` | `AuthProvider` and `useAuth`: the signed-in user, badge counts, sign-in method and the actions around them. |
| `badges.js` | `readBadges`: the review and unseen-flag counts, taken from the badges answer, else from the user object (there is a test next to it). |
| `useBadges.js` | Hook that reads those counts from the session through `readBadges`; used by the user menu and the start page. |
| `notify.jsx` | `NotifyProvider` and `useNotify`: the list of banners with `show`, `dismiss` and `newId`. |

## How it works

`AuthProvider` starts by asking `/api/auth/config/` until the server answers (up to 60 seconds, every 3 seconds, so a Function that is waking up is waited for instead of guessed at). With the returned `auth_mode` it then:

1. fetches the CSRF cookie unless the mode is `swa`;
2. asks `/api/auth/me/`; only a 401 or 403 counts as "nobody signed in" (`lib/authStart.js`), any other failure leaves the person signed out with an unknown sign-in method, and the login page then offers a retry;
3. in `swa` mode (Azure), reads the person's name from `/.auth/me` and saves it with `PATCH /api/auth/profile/` when it differs.

`user` is `undefined` while loading, `null` when signed out and an object when signed in. The value also exposes `badges` (loaded after the user is known), `authMode`, `retry`, `login`, `logout` (in `swa` mode this navigates to the Static Web Apps sign-out URL), `savePreferences` and `refreshUser` (reloads the user and the badges). The `auth:expired` window event fired by `lib/api.js` signs the person out locally, which shows the login page.

`NotifyProvider` keeps banners in a reducer (`lib/notifications.js`: `showBanner` replaces a banner with the same id in place, so a "taking longer" notice turns into the result). A success banner removes itself after six seconds; the other tones stay until dismissed. `show` returns the banner id. `useNotify` falls back to a no-op object outside the provider.

## Tests

The logic lives in `lib/` (`notifications.test.js`, `authStart.test.js`) and is tested there. Run `docker compose exec frontend npm test`.
