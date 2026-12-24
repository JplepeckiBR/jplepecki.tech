# Appraisal recall check (December 2026)

Listings outside Caixa that had no `appraisal`: does the source state one? Pages were read from the run's cache,
editais where robots.txt allows. "Filled" comes from a local run of the sources that existed before the newest scrapers, Caixa excluded; "checked" values were
compared with the source text.

| Source | With appraisal (before > after) | Finding for the rest |
|---|---|---|
| Rio Leilões | 2 > 20 of 23 | Was a bug: the editais say "(RE)AVALIAÇÃO: R$ ...". Two editais fail OCR |
| MV Leilões | 11 > 13 of 13 | Was a bug: "Avaliação:" and "ATRIBUO ... o valor de" |
| Sindicato | 50 > 51 of 51 | Was a bug: "atribuído ao imóvel o valor de" |
| Silas e Anderson | 9 > 10 of 14 | One was a bug (two lots in one notice). The other pages do not mention one |
| Rafael Coutinho | 49 > 50 of 138 | Lot pages name the appraisal file but not the value; robots.txt disallows the files |
| Mega Leilões | 2 > 2 of 53 | Pages say "R$ 0,00 (Não informado)"; documents are disallowed |
| Portal Zuk | 1 > 1 of 25 | Not on the page; editais are disallowed |
| Seu Imóvel BB | 0 > 0 of 19 | The card's appraisal field is empty, pages do not mention one |
| Biasi | 0 > 0 of 9 | Neither page nor edital mentions one (bank sales) |
| Lance no Leilão, Schulmann, Mondaini | unchanged | Not on the page |
| Leilão Brasil | 19 > 19 of 21 | "Não informado" or a blank in the edital |
| Gustavo Lourenço, HD Leilões | unchanged | No amount seen; lot pages not examined one by one |

A first-round minimum was never taken as an appraisal.

Hand check of newly filled values: 30 checked (10 appraisals, 10 modalities, 8 cartórios, 1 seller, 1 matrícula),
no wrong value found. The four that rested only on the name of an attached notice have since been dropped. The check was made by the assistant that wrote the rules.

## Modality rules

Filled only from evidence about the lot itself. Menus, payment terms and a bare case number prove nothing
(court editais also mention Lei 9.514, and every Rafael Coutinho page quotes art. 895 CPC).

| Evidence | Modality |
|---|---|
| The notice heading names a court and the notice has a case number | judicial |
| The lot page names the court ("Vara:") | judicial |
| A penhora is among the lot's documents (LeilãoPro) | judicial |
| The banks' direct-sale notice, "Edital VDC Instituições Financeiras", and a bank named on the page (LeilãoPro) | extrajudicial |
| The lot's own text says Lei 9.514 art. 30 or consolidated fiduciary property (Portal Zuk) | extrajudicial |
| The notice heading says "leilão extrajudicial" or Lei 9.514 | extrajudicial |

## Totals (471 listings outside Caixa)

| Field | Before | After |
|---|---|---|
| `appraisal` | 237 | 260 |
| `modality` | 302 | 383 |
| `seller` | 61 | 62 |
| `matricula` | 372 | 375 |
| `cartorio` | 301 | 340 |
| `registry_office` | 0 | 292 |

No value published before is missing after. Document rules were compared on the 723 lot and document pairs read
by both the old and the new extractor version: no field lost or changed.

## Still open

- Rafael Coutinho, Portal Zuk and Mega Leilões values that sit only in disallowed documents stay unknown.
- Sellers are rarely named as such: "pelo banco" without a name, or a "credor fiduciário" notified by a court,
  is not filled.
- One lot (PGFN "Comprei") is judicial by its penhora on one site and flagged extrajudicial by another.
