# Analytics

The site reports to Application Insights (workspace-based, so the data is also in Log Analytics). It is built to be privacy-friendly: no cookies, no browser storage, no user or session ids, query strings removed, and event properties limited to numbers and short strings (`analytics.safeProperties`). Without `VITE_APPINSIGHTS_CONNECTION_STRING` nothing is loaded or sent.

## What is reported

| Table | What | Source |
|---|---|---|
| `pageViews` | Path of every screen (`/microsoft/az-104/questions`) | `analytics.trackPage` on every route change |
| `exceptions` | React render errors (`source` = `react`) | `ErrorBoundary` |
| `customEvents` | `exam_started` (`questions`), `import_started` (`kind`, `mode`), `import_uploaded` (`megabytes`, `kind`), `import_committed` (`accepted`, sent when adding starts), `random_practice_started`, `assistant_disconnected`, `helper_turn` (`pictures`, `changed`, `tokens`: one message to the question assistant), `question_submitted` (`type`), `question_edited` (`verified`), `question_flagged` (`kind`), `progress_reset` | `analytics.trackEvent` |
| `requests`, `traces`, `exceptions` (server) | The API's own telemetry from the Function | Functions host |

Add an event by calling `analytics.trackEvent('name', { count: 3 })`; keep names `snake_case` and never pass text a person typed.

## Queries (Application Insights → Logs)

Most visited screens, last 7 days:

```kusto
pageViews
| where timestamp > ago(7d)
| summarize views = count() by name
| top 20 by views desc
```

Daily page views (an approximation of activity, since there are no user ids):

```kusto
pageViews
| where timestamp > ago(30d)
| summarize views = count() by bin(timestamp, 1d)
| render timechart
```

Exam mode and import usage:

```kusto
customEvents
| where timestamp > ago(30d)
| summarize events = count() by name, bin(timestamp, 1d)
| render columnchart
```

Imports from start to commit, with the size of what was added:

```kusto
customEvents
| where name in ("import_started", "import_committed")
| extend added = toint(customMeasurements.accepted)
| summarize started = countif(name == "import_started"), committed = countif(name == "import_committed"), questions_accepted = sum(added)
```

Front-end errors by screen:

```kusto
exceptions
| where timestamp > ago(7d) and tostring(customDimensions.source) == "react"
| summarize errors = count() by type, outerMessage
| top 20 by errors desc
```

Slow or failing API calls (server side):

```kusto
requests
| where timestamp > ago(7d)
| summarize p95_ms = percentile(duration, 95), failures = countif(success == false), calls = count() by name
| top 20 by p95_ms desc
```

## Cost

The Log Analytics workspace is capped at 0.1 GB per day (`monitoring.tf`), so telemetry can never grow the bill beyond a few cents.
