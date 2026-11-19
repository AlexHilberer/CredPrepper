# imports/jobs

## Purpose

The lifecycle of one bulk import: the REST views that create, start, review, commit and delete a job, the rules about who may see and run it, and the worker functions that do the slow steps (process a document, apply bulk decisions, add the accepted questions, purge a deleted job). The overview of the whole flow is in [../README.md](../README.md).

## Where it fits

Part of the `imports` layer. It imports `core`, `store` (mainly `store.imports`, `store.files`), `catalog`, `accounts`, `questions` and `ai`, plus its sibling packages `formats`, `matching` and, lazily, `pdf`. Imported by `imports/urls.py` (the views), by the management command `process_imports` (`processing`, `bulk`, `commit`) and by `pdf/` (`processing.download`, `fail`, `stage_candidates`, `image_prefix`, `source_name`) and `formats/` (`candidate`). The import of `pdf.job` inside `processing.process_document` is lazy because `pdf` imports this package back.

## Files

| File | What it does |
|------|--------------|
| `access.py` | Who may see a job (`load_job`: owner or admin, deleting jobs look missing), stalled and abandoned detection, `start_deleting`, the per-person limit (`check_capacity`) and the JSON shape of a job (`job_data`). |
| `areas.py` | `merged_areas`: the areas a replace load ends with (the file's names in the file's order; an exam area with the same name keeps its id, new names get new ids). Validation of a replace job uses them and the commit gives the exam that list after clearing it. |
| `area_stage.py` | `fill_missing`: the shared area stage; a ZIP question that names no area gets the exam's area the model picks (same call as the PDF sort), noted as "Area suggested"; a model failure leaves it without an area. |
| `auto_approve.py` | `run`: admin-only auto-approve; after processing it accepts every candidate without errors, discards the invalid ones, creates a proposed exam and queues the commit as the admin. |
| `bulk.py` | `run_bulk`: the worker's bulk decisions ("accept every clean candidate", "discard very likely duplicates") with progress. |
| `candidate.py` | `Candidate` (one question of an upload with its errors and issues) and `find_area`, `read_areas`, `read_panels` and `validated` (the area lookup, area list, panel dicts and editor validation both file readers use), and `AreasOnly` (lets a not yet created exam be validated). |
| `completeness.py` | `check`: the completeness gate (pictures are shown to it as `[PICTURE: alt]` markers, because it cannot see them and once discarded questions whose exhibit was only a link); Terra (batched strict-schema call, very tolerant prompt) flags questions with a severe defect (missing exhibit or answers, cut-off stem); they are discarded with the reason and can be restored by the person reviewing; a model failure flags nothing. |
| `panel_rescue.py` | `rescue`: the last staging step; a question the completeness check discarded and that has no case study or scenario is offered the file's and the exam's existing ones; Terra picks one, the check runs again with it attached, and only then the question is restored with a note (else it stays discarded). |
| `commit.py` | `run_commit`: adds the accepted candidates to the exam as Unverified questions (Verified by the admin with auto-approve; mode `replace` deletes the exam's questions and panels first and keeps the file's source numbers when they are unique), copies their pictures, creates panels, recounts and refreshes vectors. |
| `item_views.py` | The review endpoints: item list with filters and previews, edit one candidate, set one decision, queue a bulk operation. |
| `new_exam.py` | What a job says about its exam: existing exam or new exam details, provider choice, the uploader's area list, creating the exam and provider at commit. |
| `processing.py` | Worker entry points `process_document` (ZIP path, PDF dispatch), `claim`, `stage_candidates` (validate, match, save items, set review), `purge` and `fail`. |
| `state.py` | Writers for the stored job and item state: `assign` and `set_fields` (several job fields at once), `set_item_fields`, `set_decision_if_pending` (a decision made by hand is never overwritten) and `progress_every` (a progress callback that writes every 10th step). |
| `upload_views.py` | Piece-wise upload: create the job, `PUT` a piece, `complete` the file; detects PDF or ZIP by magic bytes and refuses anything else (a plain JSON file included). |
| `views.py` | List and create jobs (also the old multipart upload), start, retry, change exam, delete, commit; `begin` and `queue_job` helpers. |

## How it works

**Job record.** `store.imports.ImportJob` holds `status`, `stage` (a human text of the current step), `done`/`total` progress, `error`, `warnings`, `counts`, `committer`, token counters, and the target: `exam` (slug) or `new_exam` (dict). Writes go through `imports.update_job`, an ETag-guarded read-modify-write.

**Guarded transitions.** `views.begin(job_id, expected, change)` moves a job out of one status in a single guarded update, so a double click cannot start or commit twice. It also refuses while `stage` is the bulk stage ("Updating the decisions"). `queue_job` marks the job `failed` ("could not be queued") when sending the queue message fails, so nothing waits for a worker that was never told. Commit does the same on failure but puts the job back in `review`.

**Claiming.** `processing.claim(job_id, status, started)` succeeds only when the job still has that status and the stage "Waiting for a worker"; it then sets the stage to the started text. A second message for the same job finds the stage changed and does nothing.

**Processing a ZIP.** `process_document` downloads the source blob to a temp file, `formats.archive.read_upload` returns the document and an image mapping, `formats.json_format.read_document` splits it into meta, panels, areas and raw questions, `formats.images.rewrite_all` stages each image to `imports/<job>/images/` one at a time, `ai.image_text.read_pictures` turns text-only pictures into Markdown, then `stage_candidates` runs.

**`stage_candidates`.** Validates with `json_format.translate`, attaches PDF source pages and picture notes, finds the closest 3 existing questions (`matching.duplicates.closest`, only for an existing exam) and repeats inside the file (`within_file`), notes candidates whose case study the exam already has, saves the rows, and sets the job to `review` with `counts`. A category is `attention` for any error, `duplicate` when the best score reaches `SIMILARITY_THRESHOLD`, else `clean`. If the embedding service is down the job still reaches review with the warning "Duplicate check was not available."

**Review endpoints.** `GET items/` filters by decision and category (`FILTERS`), narrows by question type and text (this reads the documents), pages the result and returns for each candidate the draft, a preview in the question card shape (`matching.preview`), issues, errors and its matches as full question cards. `PATCH items/<i>/` stores an edited draft, re-validates it and recomputes its matches. `POST .../decision/` answers only `{index, decision}`; accepting a candidate with errors is refused. `POST bulk/` counts what the operation covers, sets the stage and queues `{job, action: bulk, operation}` (202).

**Bulk.** `run_bulk` writes the decision of each pending candidate with one guarded update that only applies while the candidate is still `pending`, so a decision made by hand meanwhile wins. The stage is always cleared at the end.

**Commit.** `run_commit` runs as the committing person (stored in `ImportJob.committer`). `add_accepted` first copies the staged pictures the accepted questions use into `uploads` (`publish_images`; for a cut figure `publish_wide` also copies its roomier "wide" picture and records `store.images.store_crop_source`, which the crop editor reads through `GET /api/crop-source/?url=`). For each candidate it replaces the staged links, reuses a panel the exam already has when the text matches (`panel_match`), validates again (a candidate that no longer validates is sent back to review), creates a missing panel once with an id derived from the job and panel key, reserves a number with retries, creates the question (with the file's `source_url`, kept for export only), copies the source pages (`questions.source_pages`) and marks the item `added` straight after. An item stores its reserved number first, so after a crash `already_created` finds the question that was made instead of adding it again. At the end it recounts the exam and refreshes vectors once. Any failure puts the job back in `review` with the reason in `error`.

**New exams.** A job can name a new exam (`exam_details`): code, title, provider (existing slug, or a proposed name) and optional area names (up to `max_given_areas`). Only an admin's commit creates the provider and exam (`ensure_provider`, `create_exam`); the review of a job with a new exam validates against the proposed area names.

**Delete.** `start_deleting` marks the job `deleting` (hidden at once) and queues `{job, action: delete}`; `processing.purge` removes its blobs, its upload blocks, its items and finally the job row, in that order so an interrupted purge can be repeated. A job that is running (and not stalled) refuses deletion.

## Interfaces

- Routes are registered in `../urls.py`; see the endpoint list in [../README.md](../README.md).
- Queue messages sent here: `{job, action: "process"}` (`start`, `retry`, a changed exam), `{job, action: "commit"}`, `{job, action: "bulk", operation: "accept_clean"|"discard_duplicates"}`, `{job, action: "delete"}`.
- Settings read from `[imports]`: `max_upload_mb`, `multipart_max_mb`, `piece_mb`, `max_active_jobs`, `abandoned_after_minutes`, `foreign_abandoned_after_hours`, `stale_hours`, `max_given_areas`.

## Tests

`backend/exams/tests/imports/` (`test_bulk_api.py`, `test_bulk_pieces.py`, `test_bulk_processing.py`, `test_bulk_commit.py`, `test_bulk_modes.py`, `test_area_stage.py`, `test_replace_areas.py`, `test_completeness.py`, `test_panel_rescue.py`, `test_exam_block.py`, `test_html_panels.py`, `test_process_imports.py`). Run `docker compose exec backend python manage.py test exams.tests.imports --parallel 4`.

## Gotchas

- Commit and bulk exclude each other through the job's `stage`; keep that check when adding a new worker step.
- `mode=replace` and `auto_approve` are accepted only from admins (`ImportStart`); replace clears the exam only when no item is `added` yet, so a resumed commit never clears twice. Pictures of the deleted questions stay in the uploads container (alpha rule).
- Commit must stay repeatable: every step (reserve number, create panel, mark item) is written so a rerun after a crash continues instead of duplicating.
- `job_data` reports a stalled running job as `failed`; `ImportRetry` accepts a failed job, a stalled `processing` job (processed again) or a stalled `committing` job (the commit is queued again; it skips what was added). Item edits and decisions are refused unless the job is in `review` (or `done` without a stage).
- A listing never fails because of clean-up: abandoned uploads are deleted best-effort inside `visible_jobs`.
