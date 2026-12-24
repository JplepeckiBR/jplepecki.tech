# How the pipeline runs

```
uv run screener --saida DIR [--anterior DIR] [--fontes a,b] [--sem-documentos] [--atualizar]
```

`screener/registry.py` finds the scrapers, one thread per source. The delay between requests is per host and
shared by all threads. Then documents, `dedupe.py`, `export.py`, market prices, coordinates (`geocode.py`) and photos (`photos.py`, see
`photos.md`) run in that order. The last two are extras with a shared deadline: `LEILOES_RUN_SECONDS` after the start.

## Adding a source

Add `screener/scrapers/<name>.py` with
`SOURCES = {"Name": scrape}`, where `scrape(client)` returns `(listings, lots_read, warning)`.
Read pages only through `client.get`, `client.get_bytes` or `client.post`: they rate-limit, cache and raise `Blocked` for
robots.txt, 403, 429 and bot challenges. A robots.txt that shuts out only named AI crawlers is not about this
scraper: the site is read and noted in `client.names_ai`.
A bank's own catalogue needs "Banco", "Caixa" or the bank's name in the source name, so that two of its pages
are never merged by address (see `CATALOGUE` in `dedupe.py`).

## Merging duplicates

Caixa's own property number (`bank_ref`, the `hdnimovel` of the CSV's link) settles it: the same number always
merges and two numbers never do. Auctioneers selling Caixa's flats print it on the lot page (PW) or in the
"Leilão SFI" notice (`sfi.py`, which also gives Nakakogue lots their address, areas and second round).

Two sites with the same price to the cent on the same street are one property even if one detail is mistyped: the
house number or area (same matrícula), or the matrícula (same number, unit and area).

Otherwise, without a number, two listings are one property when they share:

1. the same link, or the same matrícula in the same city (and registry office, when both say it);
2. the same case number, street and unit, area, appraisal or price;
3. the same street, number and unit, plus a matching area, appraisal, price or auction time;
4. with no unit: the same street and number, and both area and appraisal. Or, outside the bank catalogues, the same price to the cent on the same day (for two houses, one side may lack the date). A listing that names no unit and
   fits two different units joins neither.

A different unit, block, lot, matrícula or area keeps them apart, and so does another case number unless the
unit or matrícula is the same. A different city does too, unless case number, address and unit all agree. One auctioneer's two pages at another valuation, or
under another case at another price, are two offers. A finished lot supplies nothing to one still on sale, and a
stated share's price wins over another source's price for the property. When sources disagree on a round's date,
the earliest still to come is shown and the record is flagged `data_divergente`.

Where sources disagree, the bank or auctioneer
wins over the Sindicato's notice, which wins over an aggregator, and the record is flagged.

Each run checks its own output for leftover pairs (same street, number and unit; same matrícula and city;
same case number and address) and writes the count to `cobertura.json` as `possible_duplicates`. Pairs inside
one seller's catalogue, which the seller numbers as two properties, are counted apart.

## State and failures

There is no database: the previous run's three files are the state (`--anterior`). They keep `id` and
`first_seen` stable and hold finished listings (120 days). A listing that leaves its sources moves there.
So does an auction with no date 45 days after `first_seen`; direct sales have no such limit.

A source has failed when it raises, is blocked, returns nothing after having had lots, or returns less than
40% of the previous run. Its still-open listings are kept for up to 14 days and `sources[].ok` is false.
A smaller fall is taken as real: what left a working source leaves the open list.
When the seller itself has suspended sales (`Blocked` saying so), nothing is kept. A Caixa list older than the
one already published is ignored and the published rows stay.

## cobertura.json

Lots and open listings per source, duplicates merged, the share of records with each key field (overall and
per source) and the last 60 runs.

## In GitHub Actions

`leiloes-refresh.yml` runs about once a day, when the data is at least 20 hours old, commits the files to the branch
`leiloes-data` and starts `deploy.yml`.
It publishes nothing if the listing count falls below 40% of the previous one. `build.yml` and `deploy.yml`
copy the branch into `public/data/leiloes/` before building.

## O que mudou desde ontem

`screener/history.py` roda no fim do `leiloes-refresh.yml`, compara o `leiloes.json` anterior com o novo e grava
`mudancas.json` na branch `leiloes-data`:

```
{"since": "2026-12-25", "changes": [{"id": "…", "date": "2026-12-26", "kind": "preco", "from": 900000, "to": 600000}]}
```

`kind`: `preco` (o mínimo da mesma rodada caiu 1% ou mais, dito pelos mesmos sites e sem divergência entre eles), `segunda` (a 1ª data passou e a 2ª, já conhecida, é a próxima) ou `rodada`
(ganhou uma data nova). Uma mudança por imóvel e por dia, só de imóveis abertos, guardadas por 8 dias. A primeira
execução só marca o ponto de partida (`since`). O passo é um extra: se falhar, os dados saem assim mesmo, e a tela
"Resumo" diz que ainda não há comparação. Uma correção nossa no preço também aparece como queda.
