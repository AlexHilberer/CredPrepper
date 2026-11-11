# store/table

## Purpose

The Azure Table Storage implementations of the store modules that can also live in SQL (`STORE_BACKEND=table`, the default). They are deleted module by module at the SQL cut-over.

## Where it fits

Part of the `store` layer. The public module `exams/store/<name>.py` imports from here or from `store/sql/` by `STORE_BACKEND`; callers never import this package directly. It uses `store/clients.py`, `tables.py`, `documents.py` and `concurrency.py`.

## Files

| File | What it does |
|------|--------------|
| `catalog.py` | Providers and exams as JSON documents in the `providers` and `exams` tables; listing reads the whole partition. |
| `attempts.py` | Exam attempts as JSON documents (row key `<user>|<id>`). |
| `exports.py` | PDF export records as JSON documents and the export queue name. |
| `flags.py` | Question flags as JSON documents with light columns user, status, kind, number, created_at. |
| `panels.py` | Case studies and scenarios as JSON documents in the `panels` table (light columns kind, title, ref). |
| `questions.py` | Questions as JSON documents in the `questions` table with 14 light columns; ETag compare-and-swap, batched upserts, light-row scans. |
| `users.py` | Users as JSON documents in the `users` table; `update_user` is an ETag compare-and-swap. |

## Gotchas

- A function added to a module here must be added to its `store/sql/` twin, or `STORE_BACKEND=sql` loses it.
