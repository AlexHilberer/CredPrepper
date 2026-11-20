# Question form parts

The form building blocks shared by the question editor and the import review's candidate dialog.

## Purpose

The form building blocks that the question editor and the import review's candidate dialog share: the per-type answer editors, the numbered section card, option examples, the type switcher, the similar-question panel, the draft validation and the problem list. Keeping them here means a question is edited the same way wherever it is edited.

## Where it fits

A feature folder that is not routed itself. It imports `shared/` and `domain/` (`draftConvert`, `QuestionCard`, `dragDrop`, `questionTypes`, `similarity`, `listOps`, `FormBits`, `Segmented`, `Switch`, `HelpTip`). The dependency rule gives two features the right to import it: `features/editor` and `features/imports`; no other feature may. The assistant sub-folder has its own [README](assistant/README.md).

```mermaid
flowchart TD
  editor[features/editor] --> form[features/question-form]
  imports[features/imports] --> form
  form --> domain[domain/question: draftConvert, QuestionCard, similarity]
  form --> shared[shared/ui, shared/lib]
  form --> helper[assistant/]
```

## Files

| File | What it does |
|------|--------------|
| `SectionCard.jsx` | A numbered form section with title, help tip, status chip (problems, done, optional) and an optional collapsed row. |
| `QuestionForm.jsx` | Sections 1 to 3 (type, area, text, answers, explanation) for the editor page and, with `isCompact`, for the import dialog: no cards, assistant inline via `helper`. `children` follow the explanation. |
| `useDraftHelper.js` | The assistant for a draft plus sending a pasted picture to it. |
| `editorHelp.js` | The text behind each section's "?". |
| `TypeSwitcher.jsx` | Radio pills for the question types and a line describing the chosen one. |
| `ChoicesEditor.jsx` | Multiple choice: choices with a correct tick each, add, remove and reorder. |
| `DropdownEditor.jsx` | Dropdown questions: blanks with options and one correct option, in rows or inside a template. |
| `DragDropEditor.jsx` | Drag and drop: items, drop targets, correct item per target, reuse switch, rows or template layout. |
| `StatementsEditor.jsx` | Statements: one row per statement with a Yes or No answer picker. |
| `EditorRow.jsx` | One list row: an input with its remove button and error; extra controls before or after the input. |
| `PlaceholderCardHeader.jsx` | The header of a dropdown or target card: label input in rows layout, else the `{{id}}` code, and Remove. |
| `useTemplatedList.js` | Edits blanks or targets that can also sit in a template: layout change, add, remove with placeholder, template wiring. |
| `TemplateField.jsx` | The layout picker (rows or template) and the template text with placeholder insertion. |
| `OptionExamples.jsx` | One example accordion per answer option, with a preview and a "Use this example" button. |
| `optionExamples.js` | The example data per type, which examples apply to the current draft (`activeExampleIds`) and how an example fills the draft. |
| `SimilarPanel.jsx` | The Compare tab: the draft beside one of the three closest existing questions, a picker, and `MatchCard` for the lists in the import review. |
| `draftValidate.js` | Client-side checks of a draft; the error keys are the same field paths the server returns. |
| `editorProblems.js` | Turns error paths into a labelled problem list with a section number and field id; section status helper. |

## How it works

- Every editor component takes `{ draft, update, errors }`: `draft` is the form state from `domain/question/draftConvert.js` (`emptyDraft`, `questionToDraft`, `draftToSubmission`, `draftToQuestion`), `update(patch)` merges a change and `errors` is keyed by field path such as `payload.blanks.0.options`.
- Field ids (`editor-stem`, `editor-area`, `answer-0`, ...) are what `editorProblems` and the editor's `focusField` use to jump from a listed problem to its input.
- `optionExamples` shows only the examples that fit what is chosen: single or several ticked choices, the dropdown or drag and drop layout, reuse, an ordering when the targets are named "Step n", statements, custom.
- `SimilarPanel` shows the server's 503 text (for example the used-up model budget) when the search is unavailable. It and `MatchCard` render results of `POST /api/exams/<slug>/questions/similar/`; the threshold bands (`similar` from 0.85, `strong` from 0.93 by default) come from `domain/question/similarity.js` and from the API response.

- The error keys in `draftValidate.js` are the field paths the server's validation returns, so `editorProblems` can place a client or server problem under the same section. `optionExamples.test.js` checks that every example is a valid question.

## Interfaces

No endpoints of its own. The form speaks the editor's internal payload shape (`choices`, `blanks`, `statements`, `slots`, `items`, `template`, `templateMode`, `reuse`).

## Tests

Vitest tests next to the files: `draftValidate.test.js`, `editorHelp.test.js`, `editorProblems.test.js`, `optionExamples.test.js`. Run `docker compose exec frontend npm test`. UI checks (`frontend/uicheck/run.sh <name>`, backend with `AUTH_MODE=local`): `editor` (layout, tooltips, the example of each chosen option), `import_dialog` and `helper` (the same parts inside the import review dialog).
