# imports/formats

Reads the ZIP files that people upload and turns their JSON into candidate questions for the import review.

## Purpose

This package opens an upload safely (size limits, no path tricks), finds and checks the pictures, and translates the questions of the JSON document into the submissions the question editor sends, with every problem reported under the path used in the user's own file. No model is involved here. Only ZIP archives are accepted: one JSON file in the public question format plus optional pictures.

## Where it fits

Part of the `imports` layer. It imports `core` (image rules), `questions` (`question_validation`, `schema`) and `store.records`, and `imports.jobs.candidate` for the `Candidate` and `AreasOnly` classes. It is imported only by `imports/jobs/processing.py`, which calls it while processing a job.

```mermaid
flowchart LR
    ZIP["ZIP upload"] --> A["archive.read_upload<br/>safe entries, one JSON, lazy images"]
    A --> J["json_format.read_document<br/>meta, panels, areas, questions"]
    J --> I["images.rewrite_all<br/>stage pictures, rewrite links"]
    I --> T["json_format.translate<br/>one Candidate per question"]
    T --> V["questions.schema and<br/>question_validation"]
```

## Files

| File | What it does |
|------|--------------|
| `archive.py` | Safe reader for a `.zip` upload: limits, path checks, lazy image access, magic-byte image check. |
| `images.py` | Finds `![...](link)` image links in the document, checks each file and rewrites the links to the staged copies. |
| `json_format.py` | Splits a document into meta, panels, areas and questions, and translates the questions into candidates (the `certprepper-import/v1` layout and flat bank documents without a `format` field are read here too). |
| `json_v2.py` | The same for the public format v2 (`certprepper-questions/v2`), with errors keyed by the v2 path. |
| `example.json` | A complete v2 example with one question per variant, case study and scenario panels. |
| `example_v1.json` | The same questions in the `certprepper-import/v1` layout. |

## How it works

**Accepted files.** A ZIP that holds exactly one JSON file (outside `scenarios/` and `case_studies/` folders) and the images. A single top folder inside the ZIP is ignored. The `format` field selects the layout:

- `certprepper-questions/v2`: the public format (types `choice`, `dropdown`, `matching`, `ordering`, `statements`, `reveal`, correct answers marked where they belong, case studies under `case_studies`), described in [../../questions/schema/README.md](../../questions/schema/README.md). Questions are checked with `schema.check_question`, converted with `schema.to_internal`, and internal error paths are mapped back with `schema.v2_path`.
- `certprepper-import/v1` (questions with `type`, `stem`, `payload`, panels under `panels` with `markdown`), or no `format` at all (flat fields such as `stemRaw`, `topic`, `answerText`, `choices`; `area` or `topic` names the area).

An unknown `format` value is refused. Top-level `provider`, `exam` (`code`, `title`, `official_url`, `level`) and `areas` fill the details of a new exam. Per question: an optional `retired` flag, `source_url` (https only, up to 500 characters) and notes (up to 10, 300 characters each) shown to the reviewer.

**Safe archive rules** (`archive.py`):

- The upload is read from a path; the JSON inside is limited to `max_json_document_mb` (200 MB) and decoded as UTF-8 (a BOM is accepted). It is parsed in memory while the images are streamed.
- A ZIP entry name that is absolute, contains `..`, a backslash or a control character fails the whole file. Entries are read with a hard cap, whatever size they claim.
- An image larger than 5 MB fails the file. Images are not unpacked up front: `ZipImages` reads each one from the archive when asked, so a large ZIP is never in memory.
- Damaged, encrypted or unsupported ZIPs give a readable error. A ZIP with two JSON files is refused.

**Image rules** (`images.py`):

- Only Markdown image links are looked at, with bounded lengths (`MAX_STRING` 120,000 characters per text).
- A link may be a relative path found in the ZIP or a `data:` URI with base64. Remote URLs (`http:`, `//`) are never fetched and give an error telling the uploader to put the image in the ZIP.
- The type is decided by magic bytes (PNG, JPEG, GIF, WebP, up to 5 MB), not by the file name. The staged name is the first 20 hex digits of the SHA-1 of the content, so identical pictures are stored once; the link becomes `/api/imports/<job>/images/<name>`.
- A question with a bad picture keeps its raw text, gets the error `images`, and is categorised "needs attention". A bad picture in a panel marks every question that uses the panel.
- `Sink` hands each image to the store at once and forgets it.

**Translation.** `translate` returns one `Candidate` per raw question. A question that is not an object, has an unknown type, unknown panel or unknown area gets an error under its path. The area is matched by name ignoring case. For v1 and flat documents, missing choice labels (A, B, ...), blank ids and slot ids are filled in (`with_ids`). Validation is the editor's own (`validate_submission`) against the file's areas or the exam's; problems never raise, they are listed per field path.

## Interfaces

- `archive.read_upload(path)` returns `(document, images)`; `json_format.read_document(document)` returns `(meta, panels, area_names, raw_questions)`; `json_format.translate(raw, areas, panels, v2)` returns candidates; `images.rewrite_all(raw, panels, files, base_url, put)` stages pictures.
- Setting: `[imports] max_json_document_mb`. No tables, queues or endpoints of its own.

## Tests

`backend/exams/tests/imports/test_bulk_json.py` and `test_bulk_v2.py` (formats, archives, images, error paths). Both example files must stay valid: `example_v1.json` is read by the JSON, API and commit tests, `example.json` by the v2 tests. Run `docker compose exec backend python manage.py test exams.tests.imports --parallel 4`.
