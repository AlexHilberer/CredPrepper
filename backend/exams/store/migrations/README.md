# store/migrations

## Purpose

The Django migrations of the SQL models in `exams/store/`, used only with `STORE_BACKEND=sql`.

## Where it fits

`config/settings.py` points `MIGRATION_MODULES` here (`{"exams": "exams.store.migrations"}`). The package belongs to the `store` layer: a migration imports `django.db` and nothing from `exams`. With `STORE_BACKEND=table` nothing here runs.

## Files

| File | What it does |
|------|--------------|
| `0003_attempt_export_flag.py` | Creates the attempt, export and flag tables. |
| `0002_panel_question.py` | Creates the panel and question tables. |
| `0001_initial.py` | Creates the provider, exam, exam area, user and maintained-exam tables. |

## Conventions

- Generate migrations with `STORE_BACKEND=sql python manage.py makemigrations exams`, review them and commit them.
- Deploys run `manage.py migrate` before the API starts (added with the SQL cut-over).
