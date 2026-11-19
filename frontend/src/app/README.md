# app

## Purpose

The application shell: the top bar, the route table, the user menu in the corner, the notification banners and the theme toggle. It wires screens from `features/` together and owns no business logic.

## Where it fits

The top layer. It may import `shared/`, `domain/` and `features/`. Only `src/main.jsx` imports it (`App.jsx`), and `styles/index.js` loads its stylesheets `styles/app/shell.css` and `styles/app/loader.css`.

## Files

| File | What it does |
|------|--------------|
| `App.jsx` | The shell and the route table (listed in the README of `src/`): app bar with brand and theme toggle, the loading screen (not for a person Static Web Apps knows to be signed out), spinner, login page or routes depending on the session, page-view tracking, error boundary reset on every path change. |
| `PrevisionzLoader.jsx` | The loading screen with the animated Previsionz logo (SVG and CSS, logo shapes in `previsionzLogoData.js`): shown once per page load while the app starts, at least 2 s so the animation gets going, then for as long as it takes until `ready` (everything loaded); scales with width and height (`min(80vw, 480px, 80vh)`), shows "Waking up the server…" after 15 s, follows `data-theme`, and is short and static with reduced motion. |
| `previsionzLogoData.js` | The traced logo shapes and gradient colours the loading screen draws (generated from the logo file; not edited by hand). |
| `loaderReady.js` | When the loading screen may go: sign-in settled and, on the start page, its data in. |
| `Banners.jsx` | Renders the current banners stacked under the app bar; a failure is an `alert` (announced at once), the others are polite `status` messages, each with a close button. |
| `ThemeToggle.jsx` | The Dark and Light pill buttons in the app bar; they show the theme that is applied now. |
| `UserMenu.jsx` | The user button at the bottom of the page and its menu: Settings, Voice practice and Admin (the last two for admins), and Log out. Arrow keys move between items; the menu closes on a route change. |

## How it works

- Access: Exam maintenance shows for admins and for people who maintain at least one exam (`user.maintained_exams`); Voice practice and Admin only for admins. The pages themselves also check, so typing the address does not help.
- The menu holds Settings, Voice practice and Admin (the last two for admins) and Log out; Import questions, Exam maintenance and My flags are buttons on the start page (`features/catalog/QuickActions.jsx`), with their badges from `shared/session/useBadges.js`.
- Banners: `useAction` (in `shared/hooks`) pushes messages into the provider of `shared/session/notify.jsx`; `Banners` only draws them. A success closes itself after six seconds, a failure stays until closed, a slow action shows a spinner.
- Theme: `ThemeToggle` calls `useTheme().select`, which saves the choice in `localStorage` and updates `data-theme` on `<html>`. Choosing Auto (follow the system) happens in Settings.

## Tests

The suite with `docker compose exec frontend npm test`.
