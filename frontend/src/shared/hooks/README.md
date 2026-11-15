# hooks

## Purpose

Reusable React hooks for loading data, running user actions with error and banner reporting, popovers, media queries, debounced values, the theme and leave warnings. Several have a small pure helper file next to them so the logic can be tested without React.

## Where it fits

Part of `shared/`; it imports only `shared/` (`lib/`, `session/`) and React. Used by `domain/`, `features/` and `app/`.

## Files

| File | What it does |
|------|--------------|
| `action.js` | Pure core of `useAction`: `errorMessage` (readable text of anything thrown) and `attempt` (runs a task, returns `{ ok, value }` or `{ ok: false, error }`). |
| `debounce.js` | `createDebouncer`: calls a callback with the last value once calls have been quiet for a delay; `cancel` drops a pending call. |
| `fetchState.js` | The three states of `useFetch`: loading, succeeded, failed (a failure keeps the previous data). |
| `latest.js` | `createLatest`: hands out a check per request that turns false once a newer request started or `cancel` was called. |
| `maintained.js` | `maintainedExams`: the exams a person maintains (admins: all), narrowed by an optional predicate. |
| `useAction.js` | Wraps an async function so a failure becomes `error` instead of an unhandled rejection, with optional banners. |
| `useClampedPage.js` | Moves to the last page once the data shows the current page is past the end. |
| `useDebouncedValue.js` | A value as it was `delay` ms ago without a newer change. |
| `useFetch.js` | Runs a loader when its dependencies change or `reload()` is called. |
| `useLeaveWarning.js` | While active, closing or reloading the tab asks for confirmation. |
| `usePagedList.js` | A server-paged list kept in the query string: reads a page, `update` of params, hide and restore of items with optimistic bookkeeping, page clamping and the `q` search box (on submit or after a delay). |
| `useMaintainedExams.js` | `{ mine, all, isLoading, error, isLoaded }` from `api.allExams`; `mine` is what the person maintains, narrowed by `filter`. |
| `useMediaQuery.js` | Whether a CSS media query currently matches, live. |
| `usePopover.js` | Open state for a dropdown: closes on an outside pointer press and on Escape, focus returns to the trigger. |
| `usePollWhile.js` | Calls a function every interval while a flag is on, waiting for it to finish; a failed call is tried again next round. |
| `useTheme.js` | The colour theme: the person's choice (`auto`, `dark`, `light`) and the theme it resolves to; all users of the hook stay in step. |

## How it works

- `useFetch(load, dependencies)` returns `{ data, error, isLoading, reload }`. Each request gets a check from `createLatest`, so the answer of an older request never replaces a newer one. When a refresh fails, the last good `data` stays and `error` is set, so a screen does not go blank; pair it with `shared/ui/Status` (`<Status fetch={x} />`).
- `useAction(fn)` returns `{ run, clearError, isBusy, error }`; `run` resolves to `true` when `fn` worked and never rejects. `useAction({ label, success, slowAfter, slowText }, fn)` also reports in banners: `label` names the action (a failure says "<label> failed: <reason>", a slow action says so after `slowAfter` ms, default 4000, or never with `slowAfter: null`), and `success` is the text, or a function of the result, shown when it worked. Without `label` and `success` it reports nothing. The banners come from `session/notify.jsx` and are drawn by `app/Banners.jsx`.
- `useTheme()` stores the choice in `localStorage['theme']` through `lib/theme.js`, sets `data-theme` on `<html>`, listens to the system's `prefers-color-scheme` and to a `theme:change` window event, so the app bar toggle and Settings stay in step.
- `usePopover({ onKeyDown })` returns `{ isOpen, toggle, close, container }`; attach `container` to the element that holds the trigger and the panel. The trigger should carry `aria-expanded` so Escape can return focus to it.

## Tests

Tests sit next to the pure helpers (`action.test.js`, `debounce.test.js`, `fetchState.test.js`, `latest.test.js`, `maintained.test.js`); the hooks themselves are exercised through the screens and the `uicheck` scripts. Run `docker compose exec frontend npm test`.

## Gotchas

- `useFetch` ignores a stale answer by request order, not by arguments: pass every value the loader uses in `dependencies`.
- `useAction` keeps the latest options and function in a ref, so a changing closure never restarts a running action.
