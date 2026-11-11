# store/sql

## Purpose

The SQL Server implementations (Django ORM, models in `store/models.py`) of the store modules that move to SQL. Selected with `STORE_BACKEND=sql`.

## Where it fits

Part of the `store` layer. The public module `exams/store/<name>.py` imports from here when `STORE_BACKEND=sql`. Functions keep the signatures and return the same record dataclasses (`store/records.py`) as their Table twins in `store/table/`, so callers do not change. Blobs, queues, progress, imports, MCP secrets and embeddings stay on the storage account.

## Files

| File | What it does |
|------|--------------|
| `attempts.py` | Exam attempts (`Attempt` model), listed newest first per person and exam. |
| `catalog.py` | Providers, exams and areas (`ExamArea` rows) with ORM queries; `save_exam` replaces the areas in one transaction. |
| `exports.py` | PDF export records (`Export` model); the queue and name helpers come from the Table module. |
| `flags.py` | Question flags (`Flag` model); `update_flag` changes a flag under a row lock. |
| `panels.py` | Panels as rows (`Panel` model) with `delete_panels` for the exam cascade. |
| `questions.py` | Questions as typed rows (`Question` model, `payload` and `flags` as JSON text); the `version` integer is the compare-and-swap counter; scans return the same light-row dicts as the Table store. Shared helpers (`counts_of`, `row_key`, `uploaded_images`) come from the Table module. |
| `users.py` | Users and the exams they maintain (`UserMaintainedExam`); `update_user` changes a user under a row lock. |

## Gotchas

- `clear_all()` in `__init__.py` is a test helper: `StorageTestCase` empties every SQL table before and after each test (no transaction rollback, because the import worker tests use more than one connection).
- Dates are ISO strings in `CharField`s, like the records, so values compare and sort the same on both stores.
