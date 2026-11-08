# app

## Purpose

The application shell: the top bar, the route table, the user menu in the corner, the notification banners and the theme toggle. It wires screens from `features/` together and owns no business logic.

## Where it fits

The top layer. It may import `shared/`, `domain/` and `features/`. Only `src/main.jsx` imports it (`App.jsx`), and `styles/index.js` loads its stylesheet `styles/app/shell.css`.

## Files

| File | What it does |
|------|--------------|
| `App.jsx` | The shell and the route table (listed in the README of `src/`): app bar with brand and theme toggle, spinner, login page or routes depending on the session, page-view tracking, error boundary reset on every path change. |
| `Banners.jsx` | Renders the current banners stacked under the app bar; a failure is an `alert` (announced at once), the others are polite `status` messages, each with a close button. |
| `ThemeToggle.jsx` | The Dark and Light pill buttons in the app bar; they show the theme that is applied now. |
| `UserMenu.jsx` | The user button at the bottom of the page and its menu: Settings, Import questions, My flags, Exam maintenance, Voice practice and Admin, and Log out. Arrow keys move between items; the menu closes on a route change. |
| `badges.js` | `readBadges`: the review and unseen-flag counts, taken from the badges answer, else from the user object, else zero. |
| `useBadges.js` | Hook that reads the counts from the session (`useAuth`) through `readBadges`. |

## How it works

- Access: Exam maintenance shows for admins and for people who maintain at least one exam (`user.maintained_exams`); Voice practice and Admin only for admins. The pages themselves also check, so typing the address does not help.
- Badges: the maintenance item shows `user.review_count` plus the number of flags to review; My flags shows the number of unseen answers. The counts come from `GET /api/auth/badges/` through the session and are refreshed when `refreshUser()` runs.
- Banners: `useAction` (in `shared/hooks`) pushes messages into the provider of `shared/session/notify.jsx`; `Banners` only draws them. A success closes itself after six seconds, a failure stays until closed, a slow action shows a spinner.
- Theme: `ThemeToggle` calls `useTheme().select`, which saves the choice in `localStorage` and updates `data-theme` on `<html>`. Choosing Auto (follow the system) happens in Settings.

## Tests

`badges.js` has a test next to it. Run the suite with `docker compose exec frontend npm test`.
