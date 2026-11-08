# assets

## Purpose

Static files bundled into the app by Vite. At present these are the provider logos.

## Where it fits

Not code. `features/catalog/ProviderLogo.jsx` is the only file that reads this folder. Files that must be served as they are (the favicon, the Static Web App config, the example ZIP) live in `frontend/public/` instead.

## Files

| File | What it does |
|------|--------------|
| `providers/` | One SVG logo per provider, named `<provider-slug>.svg`: `amazon`, `anthropic`, `databricks`, `google`, `istqb`, `microsoft`, `nvidia`, `snowflake`. |

## How it works

`ProviderLogo` loads every `providers/*.svg` at build time with `import.meta.glob(..., { eager: true, query: '?url' })` and builds a map from file name (the provider's slug) to the bundled URL. For a provider it uses, in order: the `logo_url` an admin uploaded (stored in the `uploads` container and served at `/api/uploads/`), the bundled file of the same slug, and finally a round badge with the provider's first letter. To add a logo for a new provider, add `<slug>.svg` here; no code change is needed.

## Gotchas

- The file name must equal the provider's slug exactly, otherwise the fallback letter shows.
- Logos are shown on both the dark and the light theme, so use artwork that is readable on both backgrounds.
