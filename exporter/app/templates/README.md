# LaTeX templates

## Purpose

The two Jinja templates that produce the LaTeX source of an exam booklet. `document.tex.j2` is the whole document (preamble, styles, placement macros, title page, contents, sections, appendix); `question.tex.j2` holds the macros for one question, its solution and a case study or scenario. They are rendered by `app/render.py` with data prepared by `app/model.py`.

## Where it fits

Part of the exporter worker (see the exporter README). `render.py` loads this folder with a Jinja environment and renders `document.tex.j2`, which imports `question.tex.j2` as `q`. The output goes to `compile.py`, which runs LuaLaTeX twice. The templates never see raw user text: every value reaching them is either already LaTeX produced by pandoc or a string escaped with `latex_escape` or `breakable_escape`.

## Files

| File | What it does |
|------|--------------|
| `document.tex.j2` | Packages and fonts, colours, boxes (`tcolorbox` styles for question, solution, case study, code), the placement macros, title page with the filter summary, contents, one section per area, the appendix of case studies and scenarios. |
| `question.tex.j2` | Jinja macros: `question`, `solution`, `body` per type (multiple choice, dropdown, drag and drop, statements, reveal), `item_pool`, `target_table`, `statements_table`, `template_box`, `tags`, `bullets`, `panel` (appendix) and `inline_panel`. |

## How it works

- Delimiters are not the Jinja defaults, because `{{` and `{%` are common in LaTeX and in question text: blocks are `((* ... *))`, variables `((( ... )))`, comments `((# ... #))`. The environment uses `trim_blocks`, `lstrip_blocks`, no autoescape and `StrictUndefined`, so a missing field fails the build instead of printing nothing.
- A question is a `questionpart` environment, a solution a `solutionpart`; each is captured with `NewEnviron`, set into a box (`\questionbox`, `\solutionbox`) so its height is known, and then placed by `\flushquestion`. The placement unit rules:
  - a question and its solution are placed as one unbreakable unit when they fit on a page;
  - otherwise the question stays whole and the solution follows it;
  - only a question taller than a page may split (`TALLQ` is written to the log then);
  - a solution taller than a page breaks across pages.
- Case studies and scenarios: in the appendix (`casestudy` environment, numbered A.1, A.2, ..., questions point to them by page reference) or inline (`panelpart`). An inline panel is held back and placed in one unit with the question that follows it; a panel taller than half a page is placed at once by the older logic, and breaks across pages when taller than a page. The "(page N)" pointer exists only for appendix panels.
- Drag and drop always prints lettered items in a box, an optional template with dashed drop zones, and a targets table (the solution uses the same table with the correct item). Dropdowns use solid numbered badges, so the two types never look alike.
- The title page lists the filters that were used (`filter_summary` in `render.py`). The contents appear only for an area-ordered booklet with more than one section; a random order has one section without a title.

## Interfaces

The data contract is set by `app/render.py` and `app/model.py`: the template receives `exam`, `logo_path`, `question_count`, `generated`, `summary`, `sections` (entries of kind `question` or `panel`), `appendix`, `appendix_title`, `has_toc`, `solutions` and `explanations`. A change of a field name must be made in both places.

## Tests

The exporter tests render and compile real documents: `exporter/tests/test_render.py` and `test_export.py` (placement, page splitting, case studies, scenarios). Run `docker compose exec exporter pytest -q` with Azurite running.

## Gotchas

- A Jinja `((* if *))` ... `((* endif *))` directly after a `\label{...}%` line swallows the line break (`trim_blocks`) and comments out the next line; put the condition on its own lines.
- A breakable `tcolorbox` that must break across pages has to be placed inside the environment that holds `\BODY`. Copying the body with `\let` into a macro and placing it later clipped a box taller than a page, which is why `\questionbody` and `\solutionbody` are kept for the breakable fallback.
- No verbatim: bodies are captured and typeset twice, and verbatim cannot survive that. Code is typeset by the `codetext` box.
- Terminate control words before template values (`\enspace{}((( x )))`), or the value glues onto the command.
- Escape every plain string. Single-line fields (options, items, answers) use `breakable_escape`, which also collapses line breaks and lets long words wrap.
- Floats are not allowed in boxes, so `convert.py` rewrites figures into centred blocks, and pandoc's longtables into plain tables in a `tablebox`.
