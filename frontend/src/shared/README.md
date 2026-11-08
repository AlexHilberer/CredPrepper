# shared

## Purpose

Code with no knowledge of exams or questions that every other layer can use: generic UI components, plain logic helpers, React hooks and the session providers (sign-in state and banners).

## Where it fits

The bottom layer. It imports nothing outside `shared/` (checked by `src/architecture.test.js`). It is used by `domain/`, `features/` and `app/`, and by `main.jsx` (the two providers).

| Folder | Contents |
|--------|----------|
| [ui/](ui/README.md) | Generic components: dialogs, tabs, switches, the Markdown field with picture crop, form pieces. |
| [lib/](lib/README.md) | Pure logic and the API client; includes the analytics wrapper. |
| [hooks/](hooks/README.md) | `useFetch`, `useAction`, `usePopover`, `useTheme` and other hooks. |
| [session/](session/README.md) | `AuthProvider` and `NotifyProvider`, which hold the signed-in user and the banners. |

## How it works

- `lib/` holds logic as plain functions so it can be tested without React; hooks and components in `hooks/` and `ui/` are thin wrappers around it.
- Requests go through one client (`lib/api.js`), which adds the headers the backend requires, caches a few reads for five minutes and signals an expired session.
- Failures and successes of user actions are reported through banners (`hooks/useAction.js` and `session/notify.jsx`).
- Where `shared/` needs something from the page (the user, the banners), it gets it through a context provider mounted in `main.jsx`; outside a provider, `useNotify` does nothing, which keeps component tests simple.

## Tests

Tests sit next to the files in each subfolder. Run `docker compose exec frontend npm test`.
