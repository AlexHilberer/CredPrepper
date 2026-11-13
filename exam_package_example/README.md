# exam_package_example

A small, made-up exam package in the upload layout, to copy when adding a new exam.

## Purpose

Shows the layout and every question type of the `certprepper-questions/v2` format with placeholder pictures.

## Where it fits

The real banks live in `exam_questions/` (git-ignored) and are loaded with `manage.py upload_packages <folder>`. This folder has the same shape and loads the same way (`manage.py upload_packages exam_package_example --inline --auto-approve --no-match` against a local stack); all 15 questions pass the format check. The format itself is described in [`backend/exams/imports/README.md`](../backend/exams/imports/README.md) and the full reference example is `backend/exams/imports/formats/example.json`.

## Files

| File | Purpose |
|---|---|
| `providers.json` | Name and level list of each provider folder (`acme`) |
| `acme/` | The provider folder; `acme/acme-101/exam.json` holds the exam block, areas, case studies and one question of each type (choice, dropdown, matching, ordering, statements, reveal), and `acme/acme-101/images/` the placeholder pictures that the questions link as `images/<name>` |

## Gotchas

- `area` must match a name in the file's `areas`; a question links a case study by its `id` in `case_study`.
- Image links are relative to the exam's folder, and the exam code becomes the exam's slug.
