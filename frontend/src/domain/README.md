# domain

The middle layer of the frontend: building blocks that know what a question, an exam or a flag is, but that belong to no single screen.

## Purpose

The question card with one renderer per question type, grading and scoring rules, flag and retire dialogs, the question check pieces, and the dialogs that create or delete exams and providers. Several features share them, so a question looks and behaves the same wherever it appears.

## Where it fits

```mermaid
flowchart TB
  app[app/] --> features[features/]
  features --> domain[domain/]
  features --> shared[shared/]
  domain --> shared
```

`domain/` may import `shared/` and other files of `domain/`; it never imports `features/` or `app/` (enforced by `src/architecture.test.js`). It is used by catalog, practice, exam-mode, editor, imports, question-form, review and admin.

| Folder                          | Contents                                                                                                                                                                            |
| ------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| [question/](question/README.md) | `QuestionCard`, the renderers per type, grading, drag and drop rules, flag and retire pieces, draft conversion for the editor, similar-question logic, source pages of PDF imports. |
| [check/](check/README.md)       | The question check (verifier) pieces shared by the editor and the review tabs: `QuestionCheck`, `CheckResult`, polling and helpers.                                                 |
| [study/](study/README.md)       | The shared study pieces: the filter menu (areas, kinds, tags, difficult mark, memory), the Leitner box rules, the person's study record (`useStudy`) and the tag control.           |
| [exam/](exam/README.md)         | Exam scoring and clock, the stored exam session, the PDF export dialog, the area editor, and the dialogs for new exams, providers and deletion.                                     |

## How it works

- Question shape: the API sends `{ number, type, stem, explanation, answer_text, payload, flags, panel }`. `payload` keeps the source field names (`choices`, `answers`, `blanks`, `slots`, `statements`, `columns`, `template`, `templateMode`, `reuse`). The types are `multiple_choice`, `dropdown`, `drag_drop`, `statements` and `answer_reveal`. An ordering question is stored as `drag_drop` and recognised by its payload (`dragDrop.isOrdering`).
- Grading runs in the browser because the answers are part of the API response. `question/grading.js` decides right or wrong for practice; `exam/examMode.js` turns responses into points for exam mode.
- Domain dialogs call `api` and report through `useAction` banners, so a failure shows its reason and a success confirms.

## Tests

Tests sit next to the pure logic of each folder. Run `docker compose exec frontend npm test`.
