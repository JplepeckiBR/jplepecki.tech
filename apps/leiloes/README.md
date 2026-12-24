# Leilões Screener

Collects property auctions and bank sales in Rio de Janeiro state, merges duplicates, adds a reference price
and publishes them at [jplepecki.tech/tools/leiloes](https://jplepecki.tech/tools/leiloes/).

## How it works

1. **Scrape**: each module in `screener/scrapers/` reads one site or platform.
2. **Read documents**: `documents.py` takes fields from editais and matrículas (text layer first, then Tesseract OCR).
3. **Merge**: `dedupe.py` joins listings of the same property.
4. **Price**: `market.py` adds a reference price per m².
5. **Publish**: `export.py` writes three JSON files to the branch `leiloes-data`, and the site is redeployed.

`.github/workflows/leiloes-refresh.yml` runs it when the data is at least 12 hours old, up to twice a day. GitHub
drops many scheduled runs, so besides its own four times a day, each scheduled site build asks for it too. To run it
now: GitHub > Actions > "Refresh leilões data" > Run workflow, with "Refresh only if due" left off.

## Run it locally

Needs [uv](https://docs.astral.sh/uv/). `poppler-utils`, `tesseract-ocr` and `tesseract-ocr-por` are optional: without
them documents are not read.

```sh
cd apps/leiloes
uv run screener --saida output --anterior output     # scrape everything
uv run screener --saida output --anterior output --fontes caixa --sem-documentos
uv run pytest
```

To see the result on the page, copy `output/*.json` to `public/data/leiloes/` in the repo root and run `npm run dev`.

## By hand

- **Caixa list:** the official CSV is tried on every run. When Caixa refuses, the copy in `data/caixa/` is used and the
  page shows its date. To refresh it, download the RJ list in a browser and replace the file.
- **Market prices:** rebuild monthly with `uv run --with openpyxl --with pdfplumber python -m screener.market_build` (see `docs/market.md`).

## Docs

| File | About |
|---|---|
| [data-contract.md](docs/data-contract.md) | Every field, and the rules all parts follow |
| [sources.md](docs/sources.md) | Sites used, skipped and why |
| [pipeline.md](docs/pipeline.md) | Merging rules, history, failures |
| [documents.md](docs/documents.md) | Reading editais, with measured accuracy |
| [market.md](docs/market.md), [estimate.md](docs/estimate.md) | Reference prices and the return estimate |

## Rules

- Never get around a block, a CAPTCHA or a login. Skip the site and write it down in `docs/sources.md`.
- One request every 3 seconds per site.
- No names, CPF or contacts of private people in the data, the tests or the CI cache. This repo is public.
