# lib

## Purpose

Plain JavaScript modules without React: the API client and its helpers, the read cache, optimistic updates, banner and theme logic, Markdown and picture helpers, list and page maths, and the analytics wrapper. Keeping logic here makes it testable without a DOM.

## Where it fits

Part of `shared/`; it imports only other files of `shared/`. Hooks, components, domain code and features call into it. Every file has a Vitest test next to it, except a few one-liners noted below.

## Files

| File | What it does |
|------|--------------|
| `analytics.js` | Privacy-friendly Application Insights wrapper: `trackPage`, `trackEvent`, `trackError` (see "Analytics" below). |
| `api.js` | The `api` object, one method per backend endpoint, built on one `request` function (see "How it works"). |
| `apiErrors.js` | Reads error bodies: `fieldErrors` (DRF `{field: [message]}` to `{field: message}`), `isSessionExpired`, `readJson`, `failureOf` (an `Error` with `status` and `fields`). |
| `authStart.js` | `currentUserOrNull`: a 401 or 403 from `/api/auth/me/` means signed out, anything else is rethrown. |
| `cropBox.js` | Box maths for the picture cropper: clamp inside the image, drag a handle, build a box between two points, compare boxes. |
| `focusTrap.js` | The focusable selector and the Tab wrap-around index used by `Dialog`. |
| `format.js` | Number, date, date-time and short-day formatting in one locale (`en-GB`; an unparsable date gives an empty string) and `pluralize(count, noun, verbs?)`. |
| `listOps.js` | Immutable list helpers (`insertAt` for text, `replaceAt`, `removeAt`, `move`, `toggleItem`, `shiftAnswer`, `nextId`, `removePlaceholder`). |
| `markdownFormat.js` | `applyFormat(text, start, end, kind)`: wraps or prefixes a selection for bold, italic, underline, strike, code, heading, bullet, numbered and link. |
| `markdownImages.js` | Finds the app's own pictures in Markdown, replaces a link, and splits a text into text and image segments and back. |
| `notifications.js` | Banner logic: tones, lifetime (success 6 s), failure and slow wording, `showBanner` and `dismissBanner`. |
| `optimistic.js` | `optimistically({ apply, revert, save })` and set helpers `withId` and `withoutId`. |
| `pagination.js` | Page size constants, page number list with gaps, parsing of `page` and `size` from the URL, `clampPage`. |
| `polling.js` | `pollUntil` (ask until an answer, a timeout or cancellation), `pause` and the wake-up timings. |
| `query.js` | `queryString(params)` (`?a=1&a=2`; arrays repeat the key; '', null, undefined and false are skipped) and `paramValues`. |
| `storage.js` | `safeStorage(storage, onError)`: `get`, `set` and `remove` that never throw. |
| `requestCache.js` | The five-minute read cache and the rules of what is cached and what clears it. |
| `search.js` | Accent- and punctuation-insensitive search; `searchExams` puts exams whose code starts with the query first. |
| `swaAuth.js` | Static Web Apps sign-in and sign-out URLs, the person's name from `/.auth/me`, and `readEdgeSignIn` (who the platform says is signed in, answered without waking the API; unknown outside Static Web Apps). |
| `tabKeys.js` | Which tab an arrow, Home or End key moves to. |
| `textPreview.js` | A short plain-text preview of a Markdown stem (pictures become a marker, `[image]` by default; `stripHtml` drops tags instead of Markdown marks). |
| `clampShift.js` | How far to shift a popover sideways to stay inside the screen, and whether it should open above its button instead of running off the bottom (used by `HelpTip`). |
| `theme.js` | Theme choices (`auto`, `dark`, `light`), resolving auto from the system, reading and writing the saved choice. |

## How it works

### API client (`api.js`, `apiErrors.js`)

- Every call goes through `request(path, { method, body, headers })`. Unsafe methods send `X-CSRFToken` (from the cookie) and `X-Requested-With: CertPrepper`, which the backend requires instead of CSRF tokens behind the Static Web App. Bodies are JSON, `FormData` (uploads) or a raw `Blob` (import pieces).
- Question writes pass the version the page showed as `If-Match`, so the server answers 409 when someone else saved first.
- Errors become `Error` objects with `status` and `fields`. A 401, or a 403 whose text says nobody is signed in or the CSRF check failed, dispatches the `auth:expired` window event (not for `/api/auth/` paths); the session provider then shows the login page. Other 403s are ordinary errors. A network failure says the server could not be reached.

### Read cache (`requestCache.js`)

The same cacheable read asked twice while it is still on its way shares one request, and every caller gets its own copy of the answer (`api.js`).

GET answers for providers, exam lists, exam details and question pages are kept in memory for 5 minutes (copies in and out). Any write clears the cache, except harmless ones (auth reads, progress, attempts, exam start, exports, checks, similar-question search, flags, import start/bulk/items, flag seen, users). Your own edits show at once; other people's changes after at most 5 minutes. A read that began before a clear is not stored (generation counter). Review, admin, progress and auth reads are never cached. `api.forgetReads()` clears the cache by hand (a finished question check calls it, since the verifier may have changed questions).

### Optimistic updates (`optimistic.js`)

`optimistically` runs `apply` (show the result now), then `save`; if saving throws it runs `revert` and rethrows. Used by the import review, Exam maintenance, flag answers, the question card delete and the practice runner.

### Banners (`notifications.js`)

Pure rules for the messages that `hooks/useAction.js` pushes into `session/notify.jsx`: tones `success`, `error`, `slow`, `info`; a success disappears after 6 seconds, the others stay until closed; a slow notice appears after 4 seconds by default.

### Theme (`theme.js`)

The choice is stored in `localStorage['theme']` as `dark` or `light`; Auto removes the key and follows `prefers-color-scheme`. `index.html` applies it before the first paint; `hooks/useTheme.js` keeps it live.

## Analytics

`analytics.js` reports to Application Insights (workspace-based, so the data is also in Log Analytics). Without `VITE_APPINSIGHTS_CONNECTION_STRING` (a string containing `InstrumentationKey=`) nothing is loaded or sent and every call resolves to nothing. `deploy/deploy.sh frontend` builds the connection string from the Terraform output `appinsights_connection_string` into the bundle; local builds have none.

Privacy: no cookies (`disableCookiesUsage`), no browser storage (`isStorageUseDisabled`), no user or session ids (`anonymize` removes the `ai.user.*` and `ai.session.id` tags), only the path is reported (no query string or fragment), and event properties are limited. `safeProperties` keeps only finite numbers and strings up to 40 characters without runs of whitespace; everything else is dropped, so no text a person typed is sent. Booleans are not numbers or strings, so a boolean property is dropped too; send a count or a short word instead.

| Application Insights table | What is reported | Source |
|---|---|---|
| `pageViews` | Path of every screen, for example `/microsoft/az-104/questions` | `trackPage` on every route change in `app/App.jsx` |
| `exceptions` | React render errors, `source` = `react` | `shared/ui/ErrorBoundary.jsx` via `trackError` |
| `customEvents` | `exam_started` (`questions`), `random_practice_started`, `mixed_practice_started`, `import_started` (`kind`, `mode`), `import_uploaded` (`megabytes`, `kind`), `import_committed` (`accepted`, sent when adding starts), `assistant_disconnected`, `helper_turn` (`pictures`, `tokens`; `changed` is a boolean and is dropped), `question_submitted` (`type`), `question_edited` (`verified` is a boolean and is dropped), `question_flagged` (`kind`), `progress_reset` | `trackEvent` in the features |
| `requests`, `traces`, `exceptions` (server) | The API's own telemetry | Functions host, not this code |

Add an event with `analytics.trackEvent('name', { count: 3 })`: names in `snake_case`, never text a person typed.

Queries (Application Insights, Logs):

```kusto
// Most visited screens, last 7 days
pageViews
| where timestamp > ago(7d)
| summarize views = count() by name
| top 20 by views desc

// Daily page views (an approximation of activity, since there are no user ids)
pageViews
| where timestamp > ago(30d)
| summarize views = count() by bin(timestamp, 1d)
| render timechart

// Events per day
customEvents
| where timestamp > ago(30d)
| summarize events = count() by name, bin(timestamp, 1d)
| render columnchart

// Imports from start to commit, with the number of questions added
customEvents
| where name in ("import_started", "import_committed")
| extend added = toint(customDimensions.accepted)
| summarize started = countif(name == "import_started"), committed = countif(name == "import_committed"), questions_accepted = sum(added)

// Front-end errors
exceptions
| where timestamp > ago(7d) and tostring(customDimensions.source) == "react"
| summarize errors = count() by type, outerMessage
| top 20 by errors desc

// Slow or failing API calls (server side)
requests
| where timestamp > ago(7d)
| summarize p95_ms = percentile(duration, 95), failures = countif(success == false), calls = count() by name
| top 20 by p95_ms desc
```

Cost: the Log Analytics workspace is capped at 0.1 GB per day in the Terraform monitoring settings, so telemetry cannot grow the bill beyond a few cents.

## Tests

Run `docker compose exec frontend npm test`. `analytics.test.js` uses a fake SDK and checks that nothing is sent without a connection string and that identifiers and long or non-primitive properties are removed.

## Gotchas

- `trackEvent` passes the properties as custom properties, so they arrive in `customDimensions` (as text, hence `toint(...)` in the import query), not in `customMeasurements`.
- A new backend URL that should be cached, or that must not clear the cache, needs a line in `requestCache.js` (`CACHEABLE`, `HARMLESS_WRITES`).
