# domain

## Purpose

Building blocks that know what a question, an exam or a flag is, but that belong to no single screen: the question card with one renderer per question type, grading and scoring rules, flag and retire dialogs, and the dialogs that create or delete exams and providers. Several features share them.

## Where it fits

The middle layer. It may import `shared/` and other files of `domain/`; it never imports `features/` or `app/` (checked by `src/architecture.test.js`). It is used by `features/` (catalog, practice, exam-mode, editor, imports, question-form, review, admin).

| Folder | Contents |
|--------|----------|
| [question/](question/README.md) | `QuestionCard`, the renderers per type, grading, drag and drop rules, flag and retire pieces, the editor's draft conversion, similar-question logic, source pages of PDF imports. |
| [check/](check/README.md) | The question check pieces shared by the editor and the review tabs: `QuestionCheck`, `CheckResult`, polling and the helpers. |
| [exam/](exam/README.md) | Exam scoring and clock, the stored exam session, PDF export dialog, area editor, and the dialogs for new exams, providers and deletion. |

## How it works

- Question shape: the API sends `{ number, type, stem, explanation, answer_text, payload, flags, panel }`; `payload` keeps the source field names (`choices`, `answers`, `blanks`, `slots`, `statements`, `columns`, `template`, `templateMode`, `reuse`). Types are `multiple_choice`, `dropdown`, `drag_drop`, `statements` and `answer_reveal`. An ordering question is stored as `drag_drop` and recognised by its payload (`dragDrop.isOrdering`).
- Grading is client-side because the answers are in the API response. `question/grading.js` decides right or wrong (a practice answer counts as correct only when every part is), `exam/examMode.js` turns responses into points for exam mode.
- Domain dialogs call `api` and report through `useAction` banners, so a failure shows the reason and a success confirms.

## Tests

Tests sit next to the pure logic of each folder. Run `docker compose exec frontend npm test`.
