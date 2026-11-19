# imports/matching

Compares import candidates with the exam and with each other so the reviewer can judge duplicates, and previews each candidate as a question card.

## Purpose

This package tells the reviewer of an import how each candidate relates to what the exam already has: the closest existing questions (by meaning and by answer text), candidates that repeat an earlier candidate of the same file, case studies and scenarios the exam already holds, and a preview of the candidate in the shape the question card renders. Nothing here decides anything; the reviewer judges from the scores.

## Where it fits

Part of the `imports` layer. It imports `core` (`boilerplate`), `store` (questions, panels, embeddings), `ai` (`embeddings`, `foundry`, `similarity_text`), `questions` (`question_validation`) and `imports.jobs.candidate`. It is imported by `jobs/processing.py` (matching while staging), `jobs/item_views.py` (matches after an edit, previews) and `jobs/commit.py` (panel reuse).

## Files

| File | What it does |
|------|--------------|
| `duplicates.py` | `closest` (the 3 nearest existing questions per candidate), `within_file` (candidates repeating an earlier one of the same upload), the answer-text overlap signal. |
| `panel_match.py` | Finds the case study or scenario an exam already has for text that is worded slightly differently. |
| `panel_text.py` | `panel_text` (markdown, else html, of a panel record or dict), `panel_words` and `words_of`: the text and word set panels are compared by. |
| `preview.py` | A candidate as the question card shows it (answers visible), or its raw draft while invalid; `clean` runs the editor's validation. |
| `scenario.py` | Removes exam-practice boilerplate and case study background from stems before they are compared. |

## How it works

**Closest questions** (`duplicates.closest(exam, drafts, case_studies)`). Returns, per draft, up to `[duplicates] matches` (3) entries `{number, score}`, best first, or `None` when duplicate detection is off (no `FOUNDRY_ENDPOINT`).

```mermaid
flowchart LR
    D["drafts"] --> S["comparison_stems<br/>drop boilerplate and<br/>case study text"]
    S --> V["vector_matches<br/>full text, stem, tail"]
    D --> A["answer_matches<br/>answer text overlap"]
    V --> M["merge: best score per question,<br/>top 3"]
    A --> M
    M --> T["tail_checked<br/>cap by tail similarity"]
    T --> R["closest result"]
```

1. `scenario.comparison_stems` cleans the stems: known exam-practice sentences and near copies of known case study paragraphs are removed by word overlap (`core.boilerplate`), and when embeddings are on, paragraphs that paraphrase a known case study (cosine at least 0.88) are dropped too. The last two paragraphs of a stem are never dropped, because they are the question. At most 400 known paragraphs are used, each cut to 600 characters, to bound the embedding calls.
2. A draft that brings its own case study or scenario (`new_panel`) is compared in a panel-aware way: if the exam has a panel with the same text, only that panel's questions are candidates; the draft is also compared as "panel text plus stem" against the standalone questions (`queries_of`).
3. `vector_matches` embeds up to three texts per draft (full cleaned text, stem alone, and the tail of a stem longer than `long_stem_chars` = 450) and takes the best cosine with NumPy: the full text against the stored full-text vectors of the exam, the stem and the tail against the stored stem vectors. Retired questions are compared too. A draft whose stem is too short is skipped. Only questions that have stored vectors can match by meaning (`manage.py embed_questions --check` reports coverage).
4. `answer_matches` adds a second signal that ignores the stem and needs no vectors: two questions whose answer texts (choices, dropdown labels and options, statements, items, target labels, template) overlap by Jaccard at least `answer_overlap` (0.8), each with at least `min_answer_words` (8) words, score that overlap; two dropdown or drag and drop questions with the same set of correct answers (at least 2 answers and 4 words) score `same_answers_score` (0.9). Which choice is correct is never compared.
5. `merge` keeps each question's higher score and cuts to the top 3.
6. `tail_checked` caps a match at or above the threshold at the similarity of the two question tails when both stems are long, because questions of one case study share its text and differ only at the end.

A candidate is a "possible duplicate" when its best score reaches `SIMILARITY_THRESHOLD` (0.85); `SIMILARITY_STRONG` (0.93) means very likely a duplicate and is what "discard duplicates" in bulk uses.

When the embedding service fails, matching returns `None` or `{}`; the job still reaches review, with the warning "Duplicate check was not available." for an existing exam.

**Repeats inside a file** (`within_file`). The full-text vectors of all valid candidates are compared with the earlier ones in blocks of `file_rows` (500), so memory stays flat for very large files. A candidate whose best earlier twin scores at least `SIMILARITY_STRONG` gets `(position, score)`; two long stems must also repeat in their last paragraphs. The review shows "Repeats question #n of this file". An invalid candidate takes no part.

**Known panels** (`panel_match`). `known_panels(exam)` returns each panel with its word set; `find(known, markdown)` returns the panel whose text is the same by `boilerplate.same_text` (Jaccard at least 0.5, or the smaller text lying 80 percent inside the other for texts of at least 15 words, ignoring case and punctuation). While staging, the candidate gets an issue saying that panel will be used; at commit a candidate's own case study or scenario that matches one of the exam is replaced by that panel, and the panel just created for an earlier candidate counts as known too.

**Preview** (`preview.py`). `preview_of` returns what the question card needs (`type`, `stem`, `explanation`, `answer_text`, `payload` with all keys, `panel`, `area`). It validates the draft against the exam's areas, or the proposed areas of a new exam, and falls back to the raw draft when invalid. `clean` is also used by the edit endpoint.

## Interfaces

- Functions only: `closest`, `within_file`, `known_panels`, `find`, `preview_of`, `clean`, `comparison_stems`. No endpoints, tables or queues of its own; the vectors live in the `embeddings` table written by `ai.embeddings`.
- Settings: `[duplicates]` and `[boilerplate]` in `backend/config/system.toml`; `SIMILARITY_THRESHOLD` (0.85) and `SIMILARITY_STRONG` (0.93) in `[similarity]` (environment variables of the same names override). `FOUNDRY_ENDPOINT=fake` uses a local word-based embedder.

## Tests

`backend/exams/tests/imports/test_bulk_duplicates.py`, `test_panel_match.py` and `test_panel_text.py`. Run `docker compose exec backend python manage.py test exams.tests.imports --parallel 4`.
