# Question format v2 (`certprepper-questions/v2`)

One public format for questions: what you upload as JSON or ZIP, what the model fills in when it reads a PDF, and what the app can export. It has one shape per question type, the correct answer is written where it belongs, and nothing is optional-but-empty. Internally the app still stores questions in its own payload; a single adapter (`exams/questions/schema/`) converts in both directions, and a test round-trips every question of the bank through it.

## Why a new format

The current payload is one bag of ten optional keys (`choices`, `answers`, `blanks`, `statements`, `columns`, `slots`, `items`, `template`, `templateMode`, `reuse`) that every type shares, so for any question most keys are empty, and the correct answer lives in a different place per type (letters for choices, strings for blanks, strings in slots). That is hard to write by hand, easy for a model to get wrong, and an ordering question is just a drag and drop whose targets happen to be called "Step 1…". v2 fixes this at the boundary without touching storage.

## Document

```json
{
  "format": "certprepper-questions/v2",
  "provider": "Microsoft",
  "exam": { "code": "DP-700", "title": "Implementing Data Engineering Solutions Using Microsoft Fabric", "official_url": "https://…", "level": "Associate" },
  "areas": ["Ingest and transform data", "Monitor and optimize an analytics solution"],
  "case_studies": [ { "id": "contoso", "kind": "case_study", "title": "Contoso, Ltd.", "text": "Markdown of the whole case study" } ],
  "questions": [ … ]
}
```

- `provider`, `exam`, `areas`, `case_studies` are optional. When you import into an existing exam, `areas` and `exam` are ignored and each question's `area` must be one of that exam's areas.
- `kind` is `case_study` or `scenario`.
- Images are Markdown links to files in the ZIP (`![Exhibit](images/q3.png)`) or `data:` URIs. Remote URLs are rejected.

## Every question

| Field | Required | Meaning |
|---|---|---|
| `type` | yes | `choice`, `dropdown`, `matching`, `ordering`, `statements` or `reveal` |
| `text` | yes | The question as the learner reads it: the scenario sentences, requirements, code, tables and the task. Markdown. Never exam-practice boilerplate ("Note: This question is part of a series…") and never the text of a case study (use `case_study`) |
| `area` | yes (new exams: optional) | Area name |
| `case_study` | no | `id` of an entry of `case_studies` |
| `explanation` | no | Markdown |
| `source_url`, `source_number` | no | Where it came from (`https` only) and its number in the source |
| `retired` | no | `true` for a question that is no longer valid |
| `notes` | no | Short remarks for the reviewer (up to 10) |

The status of a question (verified or not) is never part of the file: everything imported starts unverified.

## Types

### `choice`
One or more correct options. Correctness is a flag on the option, so there are no letters to keep in step.

```json
{ "type": "choice", "area": "Ingest and transform data", "text": "Which item should you use to copy data from an on-premises SQL Server?",
  "choices": [ { "text": "a dataflow" }, { "text": "a data pipeline", "correct": true }, { "text": "a notebook" } ] }
```
2 to 26 choices, at least one `correct`. More than one correct means "choose N".

### `dropdown`
One or more drop-down lists. A list belongs to a `blank`; `correct` is one of its `options`.

```json
{ "type": "dropdown", "area": "…", "text": "You create a backup policy. Select the correct value for each setting.",
  "blanks": [ { "label": "Number of virtual networks", "options": ["1", "2", "3"], "correct": "1" },
              { "label": "Subnets per virtual network", "options": ["1", "2", "3"], "correct": "3" } ] }
```
When the lists sit inside a sentence or code, add a `template` with `{{id}}` placeholders (every blank needs an `id`, each used once) and a `layout`:

```json
{ "type": "dropdown", "layout": "code", "text": "How should you complete the query?",
  "template": "Readings\n| filter City == \"Copenhagen\"\n| {{op1}} Previous = prev(MeterReading)\n| {{op2}} City, Area, MeterReading",
  "blanks": [ { "id": "op1", "options": ["evaluate", "extend", "project"], "correct": "extend" },
              { "id": "op2", "options": ["evaluate", "extend", "project"], "correct": "project" } ] }
```
`layout` is `rows` (default, no template; every blank needs a `label`), `code` or `prose`. 1 to 30 blanks, 2 to 12 options per blank, options distinct.

### `matching`
Drag items onto targets. An item can be used once, or several times with `"reuse": true`; some items may be distractors.

```json
{ "type": "matching", "area": "…", "text": "Which security tool belongs to each stage? Each tool may be used more than once.", "reuse": true,
  "items": ["Penetration testing", "Static code analysis", "Threat modeling"],
  "targets": [ { "label": "Pull request", "correct": "Static code analysis" },
               { "label": "Continuous integration", "correct": "Static code analysis" },
               { "label": "Continuous delivery", "correct": "Penetration testing" } ] }
```
Targets inside a sentence or code use `id`, `template` and `layout` exactly like `dropdown`.

### `ordering`
Put steps in the correct order. `steps` is the correct sequence, `distractors` are items that do not belong. The app shuffles the pool, so the order of the file does not leak the answer.

```json
{ "type": "ordering", "area": "…", "text": "Which three actions should you perform in sequence?",
  "steps": ["Create a query that outputs a list of unique customer names.", "Create a parameter that uses the query as its list.", "Filter the Sales table by the parameter."],
  "distractors": ["Create a parameter with a manually entered list of customers.", "Duplicate the query and create a distinct list."] }
```
Internally this is a drag and drop whose targets are "Step 1…n".

### `statements`
A grid of statements with one column each.

```json
{ "type": "statements", "area": "…", "text": "For each statement, select Yes if it is true. Otherwise, select No.",
  "statements": [ { "text": "Six storage accounts will be created.", "correct": "Yes" },
                  { "text": "The accounts are created in parallel.", "correct": "No" } ] }
```
`columns` defaults to `["Yes", "No"]`; give your own (`["Configured", "Not configured"]`) and every `correct` must be one of them.

### `reveal`
For a question that cannot be answered interactively: the learner thinks, then reveals the answer. Use it only when no other type fits (for example the answer is a position among unlabeled icons in a screenshot).

```json
{ "type": "reveal", "area": "…", "text": "Which Azure portal icon should you select to open Cloud Shell?![Portal](images/q255.jpg)",
  "answer": "The Cloud Shell icon: the button with the `>_` symbol in the top toolbar, right of the search box." }
```
`answer` is text, never only an image link.

## Errors

Every problem is reported with the path in the file, for one question at a time, so a file with one broken question still imports the others:

```
questions[12].blanks[0].correct: must be one of the options
questions[40].steps: add at least 2
```

## Older files

`certprepper-import/v1` (the first import format) and the old bank layout (`stemRaw`, `topic`, flat `choices/answers/blanks/…`) are still accepted and converted. New files should use v2.

## The model's two steps

Reading a PDF takes two model calls with two schemas, neither of which is this file format:

1. **Reading** (per page window): transcribes what is on the pages into raw items: `text`, options, the answer as printed, the figures with boxes, and three separate fields that keep the noise out of the question: `boilerplate` (exam-practice text, thrown away), `case_study` (the title of its case study) and the question text itself.
2. **Converting** (per question that needs it): fills exactly one of the six v2 shapes. The schema is a union keyed by `type`, so a dropdown cannot carry choice fields. A converted question is then an ordinary v2 question.

## What stays the same

Storage, the API under `/api/`, the editor, grading and PDF export keep using the internal payload. Moving them to v2 natively is a separate step; the adapter and the round-trip test over the whole bank are what make it safe.
