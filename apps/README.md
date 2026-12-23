# apps: one folder per tool

Each tool on jplepecki.tech/tools has:

| Part | Where |
|---|---|
| Pipeline, tests, docs, requirements | `apps/<name>/` |
| Pages | `src/pages/tools/<name>/`, served at `/tools/<name>/` |
| Page logic and components | `src/lib/<name>/`, `src/components/tools/<name>/` |
| Generated data | branch `<name>-data`, copied to `public/data/<name>/` when the site is built |
| Scheduled job and tests | `.github/workflows/<name>-*.yml` |

Generated data has its own branch so daily refreshes do not fill the history of `main`.
Every route of a tool sits under one path, so a password can later be put in front of it.

To add a tool: create the folder, the pages and, if it needs data, a scheduled workflow like
`leiloes-refresh.yml`. Then add it to the list in `src/pages/tools/index.astro`.

Tools: [leiloes](leiloes/) (property auctions in Rio de Janeiro state).
