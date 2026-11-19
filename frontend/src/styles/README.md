# styles

## Purpose

All CSS of the app, written by hand as plain CSS (no preprocessor, no CSS-in-JS, no utility framework). One dark theme (terminal look) and one light theme (modern look) share the same markup and layout.

## Where it fits

`index.js` is imported once, by `src/main.jsx`. Style files follow the code layers (`shared/`, `app/`, `domain/`, `features/<name>.css`), but they are global stylesheets: class names are not scoped, so a name used in a component is looked up in the folder of that component's layer. Styles contain no logic and import nothing but each other through `index.js`.

## Files

| File | What it does |
|------|--------------|
| `index.js` | Imports every stylesheet in the order the cascade needs; the order is deliberate and fixed. |
| `shared/` | Tokens and base layout, controls, tabs, dialogs, the phone overrides and the light theme. |
| `app/` | The shell: app bar, brand, user menu, banners. |
| `domain/` | The question card and its renderers, and exam-level pieces (export dialog and similar). |
| `features/` | One file per feature area. |

## Style files

| Folder | File | Contents |
|--------|------|----------|
| `shared/` | `base.css` | `:root` tokens (the dark theme), body, headings, links, focus ring, page container, breadcrumbs, page title. |
| `shared/` | `controls.css` | Chips, buttons, inputs, switches, segmented controls, messages, spinners, pagination, help tips, rich text. |
| `shared/` | `tabs.css` | Tab strip. |
| `shared/` | `dialog.css` | Dialogs and the crop editor. |
| `shared/` | `mobile.css` | Phone overrides (`max-width: 640px`, including a taller `--app-bar-height` and the sticky exam bar) and the `pointer: coarse` tap targets (40px); loaded after the desktop rules. |
| `shared/` | `light.css` | The light theme: its token block and the overrides of terminal decorations and shadows. Loaded last. |
| `app/` | `shell.css`, `loader.css` | App bar, user menu, banners, theme toggle; the loading screen. |
| `domain/` | `question.css`, `exam.css` | Question card, answer renderers, source pages and context panels; exam and export dialogs. |
| `features/` | `account.css`, `admin.css`, `catalog.css`, `editor.css`, `exam-mode.css`, `imports.css`, `practice.css`, `question-form.css`, `review.css`, `voice.css` | One stylesheet per feature folder of the same name (the editor and the question form have one each). |

## How it works

- Cascade order (`index.js`): `shared/base`, `shared/controls`, `shared/tabs`, `shared/dialog`, `app/shell`, `domain/question`, `domain/exam`, then every feature file, then `shared/mobile` and finally `shared/light`. Later files win on equal specificity, which is why the phone rules and the light theme come last. Add a new file to `index.js` at the right place or it is not loaded.
- Tokens: colours, radii, fonts, shadows, `--app-bar-height`, `--page-width` (1240px), `--border` and `--border-dashed` (the 1px line shorthand), `--pill`, `--tap` (40px touch target), `--picture-bg` (white behind question pictures), `--user-clear` (room for the fixed user button: 232px, 64px on phones), the layers `--z-sticky`, `--z-bar`, `--z-menu`, `--z-user-menu`, `--z-dialog`, `--z-toast`, the chart series colours and `--color-on-danger` are CSS custom properties in `shared/base.css`. Use them; do not write raw colours in a feature stylesheet.
- Dark is `:root`. Light is `:root[data-theme='light']` in `shared/light.css`, which redefines the tokens and then overrides the rules that cannot be expressed by tokens, all under `[data-theme='light']`. `--font-mono` maps to Inter in light; real code uses `--font-code` in both. The terminal decorations (`# `, `## `, `_`, `:~$`, `cd ~/`, `)`, the card bar and the window dots) are `content: var(--deco-*)`; light sets all `--deco-*` to `none`, so a new decoration only needs a variable, not a light rule.
- Shared looks by selector grouping: callouts (`.message-error`, `.notice`, `.note`, `.answer-box`, `.flag-reply`, `.delete-warning`, `.upload-card-note`) take `--tone` and `--tone-soft` per selector; the sticky bottom bars (`.editor-footer`, `.import-commit-bar`, `.catalog-savebar`) share one rule in `controls.css`. `.scenario-warning` is not in the callout group because it must come after `.exam-panel`.
- Theme switching: `data-theme` on `<html>` is set before first paint by `index.html` and kept by `shared/hooks/useTheme.js` (logic in `shared/lib/theme.js`). The user's choice is `dark`, `light` or auto (follows `prefers-color-scheme`).
- Look: dark is graphite with IBM Plex Sans and Mono, `##` headings and `:~$` brand; light uses Inter, soft shadows and no terminal cues. The blue comes from the Previsionz logo: `--color-primary` `#42C9FF` for accents (borders, rings, glow, active text in the dark theme), `--color-primary-text` for text and icons (the same cyan in dark, the logo's deep `#1763ef` in light, because cyan is too pale on white), `--color-primary-fill` `#1e64fe` for filled surfaces (primary buttons, current page, badges) with white `--color-on-primary` text; warnings stay amber (`--color-warning`). Labels are written in sentence case.
- Responsive: the main breakpoint is `max-width: 640px`; other widths in use are 700 (the users table turns into cards; at 640 it overflowed), 720 (the compare dialog stacks), 1000 and 1100 px (the editor and question form show their side rail from 1100 px, the import review stacks its side column below 1000 px). Rules for reduced motion exist in the shell, controls, question and import styles.
- Format: rules are compact, short ones on a single line and longer ones with their declarations on a few lines; keep the existing layout when editing. Prettier is not run over CSS.

## Tests

None; layout is checked in a browser with the `uicheck` scripts, for example `mobile` and `mobile_widths` for phone width.

## Gotchas

- Docker Desktop's file sharing can serve a stale copy of a file that was replaced (a new inode). Write CSS files in place (edit them, do not move a new file over them); Vite polls for changes for the same reason. If a change does not show, compare `md5sum` on the host and in the container.
- Heights use `dvh` with a `vh` line before it as fallback, so sheets stay above the mobile keyboard and the browser bars.
- The phone app bar is taller than 56px (bigger theme buttons); `--app-bar-height` is raised to 64px in `mobile.css`, so sticky bars below it must use the variable.
- Class names are global. Before renaming a class used in JSX, search all style files, including `shared/mobile.css` and `shared/light.css`, which may override it.
- `base.css` also holds some layout, not only tokens (page container, breadcrumbs, page title).
