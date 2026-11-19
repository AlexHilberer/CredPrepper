# Question format v2 (`certprepper-questions/v2`)

The public question format, the adapter between it and the internal question, and the specification of the format.

## Purpose

This package defines what a user uploads inside a ZIP (a JSON file plus optional pictures), what a model is asked to produce when it converts a PDF question, and the single adapter that translates between that format and the internal question the app stores. This README is also the specification of the format.

## Where it fits

A sub-package of `questions` (layer `questions`). It imports only `exams.store.records` (for `full_payload`). It is used by `questions/model_shapes.py`, by the import formats (`imports/formats/json_v2.py`, `json_format.py`) and by the question helper. Storage, the API, the editor, grading and PDF export use the internal payload (`multiple_choice`, `dropdown`, `drag_drop`, `statements`, `answer_reveal` with one `payload` dict).

```mermaid
flowchart LR
    choice --> multiple_choice
    dropdown --> dropdown_i["dropdown"]
    matching --> drag_drop
    ordering --> drag_drop
    statements --> statements_i["statements"]
    reveal --> answer_reveal
```

Left: the six v2 types. Right: the internal types (`INTERNAL_TYPE` in `fields.py`).

## Files

| File | What it does |
|------|--------------|
| `fields.py` | The format name, the six types, which fields each type requires, the choice labels, and the map to internal types. |
| `check.py` | `SPEC` (the fields of each type in the order the model sees them; the strict defaults and the model's JSON shapes are derived from it) and `check_question`: shape check of one question (field types, unknown field names, required fields); returns `{path: message}`. |
| `convert.py` | `to_internal` and `from_internal`: v2 question to internal content and back; also `is_ordering`, which tells an ordering from a matching drag and drop. |
| `paths.py` | `v2_path`: turns the path of an error found by the editor's validators (`payload.blanks.2.answer`) into the path the user wrote (`blanks[2].correct`). |
| `canonical.py` | `canonical`: built from `from_internal`'s output; a question reduced to what matters (ids, labels and pool order ignored), to prove a conversion lost nothing. |
| `strict.py` | `to_strict` and `compact`: the form with every field present (what a strict model schema needs) and the public form with empty fields left out. |

## The format

```json
{
  "format": "certprepper-questions/v2",
  "provider": "Microsoft",
  "exam": { "code": "DP-700", "title": "Implementing Data Engineering Solutions Using Microsoft Fabric", "official_url": "https://example.com", "level": "Associate", "description": "Optional text.", "retired": false },
  "areas": ["Ingest and transform data", "Monitor and optimize an analytics solution"],
  "case_studies": [ { "id": "contoso", "kind": "case_study", "title": "Contoso, Ltd.", "text": "Markdown of the whole case study" } ],
  "questions": [ ]
}
```

- An unknown `format` is refused.
- `provider`, `exam`, `areas` and `case_studies` are optional. When importing into an existing exam, `areas` and `exam` are ignored and each question's `area` must be one of that exam's areas (compared ignoring case).
- `case_studies[].kind` is `case_study` or `scenario`. A case study gives its content as `text` (Markdown) or, when it only exists as formatted HTML (the original exam banks), as `html`; both may be present and `text` is then used for matching.
- Images are Markdown links to files in the ZIP (`![Exhibit](images/q3.png)`) or `data:` URIs; remote URLs are rejected.
- The verification status is never part of a file: everything imported starts Unverified.

### Fields of every question

| Field | Required | Meaning |
|---|---|---|
| `type` | yes | `choice`, `dropdown`, `matching`, `ordering`, `statements` or `reveal` |
| `text` | yes | The question as read by the learner, Markdown, without exam-practice boilerplate and without the case study text |
| `area` | yes (a new exam may leave it) | Area name |
| `case_study` | no | `id` of an entry of `case_studies` (an unknown id is an error) |
| `explanation` | no | Markdown |
| `source_url`, `source_number` | no | Where it came from (`https` only, 500 characters) and its number in the source |
| `retired` | no | `true` for a question that is no longer valid (honoured only for maintainers) |
| `notes` | no | Up to 10 short remarks for the reviewer |

Any other field name is an error ("Unknown field for type ...").

### `choice`

Correctness is a flag on the option, so there are no letters to keep in step. 2 to 26 choices, at least one `correct`; more than one means "choose N".

```json
{ "type": "choice", "area": "Ingest and transform data", "text": "Which item copies data from an on-premises SQL Server?",
  "choices": [ { "text": "a dataflow" }, { "text": "a data pipeline", "correct": true }, { "text": "a notebook" } ] }
```

### `dropdown`

One or more lists, each a `blank` with `options` and the `correct` one (options distinct, 2 to 12 per list).

```json
{ "type": "dropdown", "area": "Ingest and transform data", "text": "Select the correct value for each setting.",
  "blanks": [ { "label": "Virtual networks", "options": ["1", "2", "3"], "correct": "1" },
              { "label": "Subnets per network", "options": ["1", "2", "3"], "correct": "3" } ] }
```

When the lists sit inside a sentence or code, add a `template` with `{{id}}` placeholders (each blank has an `id`, each placeholder is used once; other double braces such as `${{ github.ref }}` stay literal text) and a `layout` of `code` or `prose`; `rows` is the default and has no template:

```json
{ "type": "dropdown", "layout": "code", "area": "Ingest and transform data", "text": "Complete the query.",
  "template": "Readings\n| {{op1}} Previous = prev(MeterReading)",
  "blanks": [ { "id": "op1", "options": ["evaluate", "extend", "project"], "correct": "extend" } ] }
```

### `matching`

Drag items onto targets. `reuse: true` lets an item be used more than once; spare items are distractors. Targets in a sentence or code use `id`, `template` and `layout` like `dropdown`.

```json
{ "type": "matching", "area": "Ingest and transform data", "text": "Which tool belongs to each stage?", "reuse": true,
  "items": ["Penetration testing", "Static code analysis"],
  "targets": [ { "label": "Pull request", "correct": "Static code analysis" },
               { "label": "Delivery", "correct": "Penetration testing" } ] }
```

### `ordering`

`steps` is the correct sequence (at least 2), `distractors` are items that do not belong. The app mixes the pool in a fixed order derived from the text, so the file order does not leak the answer. Internally it is a drag and drop whose targets are "Step 1" to "Step n".

```json
{ "type": "ordering", "area": "Ingest and transform data", "text": "Which actions, in sequence?",
  "steps": ["Create the query.", "Create a parameter.", "Filter the table."], "distractors": ["Duplicate the query."] }
```

### `statements`

A grid of statements with one column each. `columns` defaults to `["Yes", "No"]`; every `correct` must be one of the columns.

```json
{ "type": "statements", "area": "Ingest and transform data", "text": "Select Yes if the statement is true.",
  "statements": [ { "text": "Six accounts are created.", "correct": "Yes" }, { "text": "They run in parallel.", "correct": "No" } ] }
```

### `reveal`

For a question that cannot be answered interactively: the learner reveals the answer. `answer` must be text, never only a picture.

```json
{ "type": "reveal", "area": "Ingest and transform data", "text": "Which portal icon opens Cloud Shell?", "answer": "The button with the `>_` symbol." }
```

## How it works

- `check_question` finds shape errors first (wrong types, unknown fields, missing required fields). If the shape is fine, `to_internal` converts the question and the editor's validators (`questions/question_validation.py`) find the deeper problems, including length caps and answer membership; `v2_path` rewrites their paths into the user's own, such as `questions[12].blanks[0].correct`.
- Errors are per question, so one broken question never stops the others from importing.
- A `reveal` question with no answer text is invalid even though its shape is fine.
- `from_internal` writes only the fields that carry something; it detects an ordering with `is_ordering` (targets labelled "Step n", no template, no reuse, each item once).
- Reading a PDF takes two model calls. The reading step produces raw items (not this format). The converting step fills exactly one of the six strict shapes (`questions/model_shapes.py`, a union keyed by `type`); `strict.compact` turns the answer into a public question, which then goes through `check_question` like any uploaded one.
- Round trip: `canonical` compares a question with its `from_internal` then `to_internal` copy, ignoring ids, labels and pool order. The test in `tests/questions/test_question_schema.py` runs this over the fixtures.

## Interfaces

Imports use it through `/api/imports/` (ZIP upload). Python entry points: `check_question`, `to_internal`, `from_internal`, `v2_path`, and the constants `FORMAT`, `INTERNAL_TYPE`, `TYPES`. An example document is `backend/exams/imports/formats/example.json`.

## Tests

`backend/exams/tests/questions/test_question_schema.py`. Run `docker compose exec backend python manage.py test exams.tests.questions --parallel 4`.
