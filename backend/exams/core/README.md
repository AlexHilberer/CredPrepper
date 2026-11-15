# core

## Purpose

Small building blocks shared by every other backend area: request input helpers, the exception types and the API error handler, image rules, the page envelope for lists, Markdown to plain text, and the removal of exam-practice boilerplate from question text. Nothing here knows about tables, users or questions.

## Where it fits

The lowest layer of `backend/exams/`. It imports only Django, Django REST framework and `config.system_config` (for tunable limits), never another `exams` package. Every other area may import it: `store` takes the error types, the views take `body`, `parse_int` and `paginate`, `imports` and `ai` take the boilerplate and text helpers, `media` and `questions` take the image rules.

## Files

| File | What it does |
|------|--------------|
| `boilerplate.py` | Removes known exam-practice sentences and near copies of known case study paragraphs by word overlap (Jaccard), ignoring case, punctuation and line breaks. Also `same_text` (are two word sets the same text) used to match panels. |
| `errors.py` | Exception types raised by the data layer: `UpdateConflict`, `DocumentTooLarge`, `QuestionChanged`. Defined here so `store` can raise them without importing the API. |
| `exceptions.py` | The DRF exception handler `handle_exception` that turns those types into HTTP answers. |
| `images.py` | What counts as an image: PNG, JPEG, GIF, WebP, at most 5 MB, detected by magic bytes (SVG is refused); `upload_url` builds the link a stored upload is served at. |
| `inputs.py` | `body` (the request data must be a JSON object), `is_whole` (a real JSON integer, not a bool), `parse_int` (ASCII digits only, at most 18 digits). Odd input stays a 400. |
| `pagination.py` | `paginate(request, items)`: the page envelope `count/next/previous/results` over an in-memory list; `page_size` is capped. |
| `tally.py` | `count_by(rows, key)` and `has_duplicates(names)` (case-insensitive). |
| `clock.py` | `utc_now()`, the timezone-aware current time. |
| `text.py` | `plain_text(markdown)`: Markdown and HTML to text that can be read aloud, plus the list of pictures it refers to. |
| `data/` | `exam_practice_boilerplate.txt`: the known sentences that exam-practice material puts in front of scenario and series questions ("This question is part of a series..."), one paragraph per line. Read once when `boilerplate.py` is imported. |

## How it works

- **Error mapping.** `handle_exception` is registered as `REST_FRAMEWORK["EXCEPTION_HANDLER"]` in `config/settings.py`. `DocumentTooLarge` becomes 413, `QuestionChanged` becomes 409 ("changed by someone else"), `UpdateConflict` (an ETag write that kept colliding) becomes 503. Everything else goes to DRF's own handler.
- **Input rules.** Views call `body(request)` first, so a list or string body gives a 400 instead of an `AttributeError`. `is_whole` and `parse_int` exist because `bool` is an `int` and `str.isdigit` accepts characters such as superscript two.
- **Pagination.** `paginate` takes the already filtered list and returns the envelope and the slice. An out of range or non-numeric `page` is a 404 "Invalid page."; a bad `page_size` falls back to the default. Default and maximum sizes come from the `[pagination]` section of `system.toml`.
- **Boilerplate.**
  - `strip_boilerplate(text)` works paragraph by paragraph: paragraphs with code fences or tables are kept untouched, others lose every sentence whose word set overlaps a known sentence enough (and has enough words). Text shorter than `min_paragraph_chars` is returned as is.
  - `known_paragraphs` and `drop_known` do the same for case study paragraphs, with `keep_last` protecting the last paragraphs of a stem (the real question).
  - `same_text` says two word sets are the same text when the Jaccard score is high enough, or when the smaller set is almost inside the larger one.
  - All thresholds come from the `[boilerplate]` section of `system.toml`.
- **Plain text.** `plain_text` replaces each image by "(picture n)", unwraps code fences, turns table rows into comma separated lines, drops links, tags, headings, bullets and emphasis marks. It is used for the voice page and the MCP server, where nothing can be shown.

## Interfaces

- Settings read: `[pagination] default_size, max_size` and `[boilerplate] sentence_overlap, paragraph_overlap, min_sentence_words, min_paragraph_chars, panel_jaccard, panel_containment, panel_min_words` (each overridable with `CERTPREPPER_<SECTION>_<KEY>`).
- Django setting read: `UPLOAD_URL` (`/api/uploads/`).
- HTTP statuses added by the error handler: 409, 413, 503.

## Tests

`backend/exams/tests/core/` (boilerplate and input helpers); the layer rule is guarded by `tests/architecture/test_layers.py`.

```
docker compose exec backend python manage.py test exams.tests.core
```

## Gotchas

- The boilerplate compares word sets, so it never rewrites text; it only removes whole sentences or paragraphs. Tables and code are skipped on purpose, because their words overlap by accident.
- Do not import anything from `store` or higher here; the architecture test fails on an upward import.
