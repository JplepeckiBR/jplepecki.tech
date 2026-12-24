# Accuracy of published listing facts

Data collected 2026-12-24 02:09 UTC (23 Dec, São Paulo time), compared with source pages fetched the same evening. Seed 20261223.

## Sample
- 191 open listings: 151 from 31 auctioneer sources (6 per source that has at least 6 listings, all available where fewer) and 40 from Caixa.
  A listing shared by two sources is sampled once, so De Paula (4) and HD (2) fall below 6. The "about 100" target gave way to the per-source rule.
- Listing x 18 fields = 3,438 rows.

## How to read the verdicts
- **correct**: every auctioneer-source "correct" (except photos) carries a verbatim quote from the source, checked by a script
  against the page or its documents. The quote check proves the text exists, not that the judge read it rightly.
- **photos correct** means the picture is the one the source shows for the lot and is compatible with its kind. It does NOT prove it is that building.
  Only the first 3 photos of each listing were viewed. A banner, logo or map as the lead picture counts as wrong.
- **wrong rate** = wrong / (correct + wrong). **miss rate** = missed / (correct + wrong + missed). Unverifiable and absent are in neither.
  `*` marks a rate resting on fewer than 20 checks. **Every per-source x field rate rests on fewer than 20 checks** (at most 6 listings).
- **missed**: stated on the source page and empty in our data. Facts found only in an edital or other document are listed apart.
- Judgements were made by five AI judges and re-examined by a coordinating AI, not by a person.

## What could not be checked
- Caixa property pages (CAPTCHA) were not requested: the 40 Caixa listings test OUR PARSING of the raw CSV, not Caixa's accuracy.
  Occupancy, debts, matrícula, cartório, photos and (mostly) modality are not in the CSV.
- Rio Leilões and HD Leilões lot pages are JavaScript-only and their lot database disallows robots: only the auction-level API and documents were read.
- Photo hosts that refused robots (S3, Wix, Mega's CDN): those photos are unverifiable.
- Nothing was requested from LeilãoVip (no sampled listing came from it).

## A correction during the audit
A first judging pass filled every field not listed as an exception with "correct". It was discarded and redone with explicit,
quoted verdicts. No number here comes from it.

## Systematic problems (causes are inferred from page vs value, not from reading the parser)
| problem | examples |
|---|---|
| Who pays debts is stated and not extracted | 489071701715, 5c95c97b7367, c3fdc4c57a9f |
| Registry office (cartório) stated and not extracted, e.g. "Ofício: 9" | 838c8c6890cf, ce58f57da938 |
| Land, easement, leased part or permitted construction published as total area | cfd71147a001, d4e706ba988f, 138c0bdcd5d5, c815f74a5b32, 0c909940cdf7 |
| Banner, logo or map as the lead photo | ca94aa0db122 (Rafael Coutinho cover art), d4e706ba988f (court logo), 12c852209db2 |
| Proposal-phase dates become wrong or placeholder rounds (Rymer) | 190307c6cb7c, 5d028ac53248, 3cb8777d1b85 |
| Merging sources imports another source's (or another court case's) price and dates | a3198a1c6458, e2511a1d3cc2, b7d0dd7c5052, 289f2773f68b |
| Closing date or later sale cycles missing from rounds | 374dc0a1e8c6, 47f0fb6e09b7 |
| Opening dates published as round dates | 99326ac8f362 |
| Matrícula letter suffix dropped | cc5d498ca2bd, 7bfa46116386 |
| One unit's appraisal against a whole multi-unit lot | 29e5fe1b4439, 1eb2108bf616 |
| Appraisal and minimums differ from the page (Destak) | 69035c643da4, f42dfb3384cf |
| Wrong kind | 6643bbf2a463, 364a8c9e03ae, c16845948d5b, 289f2773f68b |

Portal Zuk note: the sampled pages showed "Encerra em 21/12" or "22/12" (already past) while still offering the lot; we publish no date.


## Headline (auctioneer sources)

- checked values (correct+wrong): 1782; wrong 57 (3.2%)
- of correct+wrong+missed 1862: missed 80 (4.3%)
- unverifiable rows: 230 of 2718; never counted as correct
- wrong values that agree with another merged source (conflicts between sources): 8 (rounds 5, price 3); without them, wrong = 2.8%
- wrong photos: 12 (banners, logos, maps)
- facts stated only in a linked edital/document and missing from our record (NOT in 'missed'): 26 (debts 14, cartorio 4, seller 4, occupancy 2, city 1, appraisal 1)

## Overall per field: auctioneer sources

151 listings.

| field | correct | wrong | missed | unverifiable | absent | changed | n checked | wrong rate | miss rate |
|---|---|---|---|---|---|---|---|---|---|
| price | 114 | 5 | 0 | 31 | 1 | 0 | 119 | 4% (5/119) | 0% (0/119) |
| price_round | 119 | 2 | 0 | 29 | 1 | 0 | 121 | 2% (2/121) | 0% (0/121) |
| rounds | 92 | 13 | 11 | 35 | 0 | 0 | 116 | 12% (13/105) | 9% (11/116) |
| appraisal | 89 | 5 | 1 | 13 | 43 | 0 | 95 | 5% (5/94) | 1% (1/95) |
| kind | 142 | 6 | 0 | 3 | 0 | 0 | 148 | 4% (6/148) | 0% (0/148) |
| city | 150 | 0 | 0 | 0 | 1 | 0 | 150 | 0% (0/150) | 0% (0/150) |
| neighbourhood | 133 | 0 | 2 | 10 | 6 | 0 | 135 | 0% (0/133) | 1% (2/135) |
| address | 137 | 1 | 2 | 8 | 3 | 0 | 140 | 1% (1/138) | 1% (2/140) |
| area_private | 34 | 0 | 6 | 10 | 101 | 0 | 40 | 0% (0/34) | 15% (6/40) |
| area_total | 85 | 9 | 1 | 10 | 46 | 0 | 95 | 10% (9/94) | 1% (1/95) |
| bedrooms | 28 | 0 | 0 | 11 | 112 | 0 | 28 | 0% (0/28) | 0% (0/28) |
| occupancy | 50 | 0 | 4 | 11 | 86 | 0 | 54 | 0% (0/50) | 7% (4/54) |
| debts | 49 | 1 | 26 | 12 | 63 | 0 | 76 | 2% (1/50) | 34% (26/76) |
| modality | 134 | 1 | 1 | 8 | 7 | 0 | 136 | 1% (1/135) | 1% (1/136) |
| seller | 30 | 0 | 2 | 11 | 108 | 0 | 32 | 0% (0/30) | 6% (2/32) |
| matricula | 124 | 2 | 7 | 5 | 13 | 0 | 133 | 2% (2/126) | 5% (7/133) |
| cartorio | 105 | 0 | 17 | 6 | 23 | 0 | 122 | 0% (0/105) | 14% (17/122) |
| photos | 110 | 12 | 0 | 17 | 12 | 0 | 122 | 10% (12/122) | 0% (0/122) |

## Caixa (40 listings, against the raw CSV copy: tests OUR PARSING, not Caixa's accuracy)

| field | correct | wrong | missed | unverifiable | absent | changed | n checked | wrong rate | miss rate |
|---|---|---|---|---|---|---|---|---|---|
| price | 40 | 0 | 0 | 0 | 0 | 0 | 40 | 0% (0/40) | 0% (0/40) |
| price_round | 40 | 0 | 0 | 0 | 0 | 0 | 40 | 0% (0/40) | 0% (0/40) |
| rounds | 40 | 0 | 0 | 0 | 0 | 0 | 40 | 0% (0/40) | 0% (0/40) |
| appraisal | 40 | 0 | 0 | 0 | 0 | 0 | 40 | 0% (0/40) | 0% (0/40) |
| kind | 40 | 0 | 0 | 0 | 0 | 0 | 40 | 0% (0/40) | 0% (0/40) |
| city | 40 | 0 | 0 | 0 | 0 | 0 | 40 | 0% (0/40) | 0% (0/40) |
| neighbourhood | 40 | 0 | 0 | 0 | 0 | 0 | 40 | 0% (0/40) | 0% (0/40) |
| address | 40 | 0 | 0 | 0 | 0 | 0 | 40 | 0% (0/40) | 0% (0/40) |
| area_private | 38 | 0 | 0 | 0 | 2 | 0 | 38 | 0% (0/38) | 0% (0/38) |
| area_total | 34 | 0 | 0 | 0 | 6 | 0 | 34 | 0% (0/34) | 0% (0/34) |
| bedrooms | 35 | 0 | 0 | 0 | 5 | 0 | 35 | 0% (0/35) | 0% (0/35) |
| occupancy | 0 | 0 | 0 | 40 | 0 | 0 | 0 | - | - |
| debts | 0 | 0 | 0 | 40 | 0 | 0 | 0 | - | - |
| modality | 6 | 0 | 0 | 34 | 0 | 0 | 6 | 0% (0/6)* | 0% (0/6)* |
| seller | 40 | 0 | 0 | 0 | 0 | 0 | 40 | 0% (0/40) | 0% (0/40) |
| matricula | 0 | 0 | 0 | 40 | 0 | 0 | 0 | - | - |
| cartorio | 0 | 0 | 0 | 40 | 0 | 0 | 0 | - | - |
| photos | 0 | 0 | 0 | 40 | 0 | 0 | 0 | - | - |

## All 191 listings together (mixes the two kinds of test above)

| field | correct | wrong | missed | unverifiable | absent | changed | n checked | wrong rate | miss rate |
|---|---|---|---|---|---|---|---|---|---|
| price | 154 | 5 | 0 | 31 | 1 | 0 | 159 | 3% (5/159) | 0% (0/159) |
| price_round | 159 | 2 | 0 | 29 | 1 | 0 | 161 | 1% (2/161) | 0% (0/161) |
| rounds | 132 | 13 | 11 | 35 | 0 | 0 | 156 | 9% (13/145) | 7% (11/156) |
| appraisal | 129 | 5 | 1 | 13 | 43 | 0 | 135 | 4% (5/134) | 1% (1/135) |
| kind | 182 | 6 | 0 | 3 | 0 | 0 | 188 | 3% (6/188) | 0% (0/188) |
| city | 190 | 0 | 0 | 0 | 1 | 0 | 190 | 0% (0/190) | 0% (0/190) |
| neighbourhood | 173 | 0 | 2 | 10 | 6 | 0 | 175 | 0% (0/173) | 1% (2/175) |
| address | 177 | 1 | 2 | 8 | 3 | 0 | 180 | 1% (1/178) | 1% (2/180) |
| area_private | 72 | 0 | 6 | 10 | 103 | 0 | 78 | 0% (0/72) | 8% (6/78) |
| area_total | 119 | 9 | 1 | 10 | 52 | 0 | 129 | 7% (9/128) | 1% (1/129) |
| bedrooms | 63 | 0 | 0 | 11 | 117 | 0 | 63 | 0% (0/63) | 0% (0/63) |
| occupancy | 50 | 0 | 4 | 51 | 86 | 0 | 54 | 0% (0/50) | 7% (4/54) |
| debts | 49 | 1 | 26 | 52 | 63 | 0 | 76 | 2% (1/50) | 34% (26/76) |
| modality | 140 | 1 | 1 | 42 | 7 | 0 | 142 | 1% (1/141) | 1% (1/142) |
| seller | 70 | 0 | 2 | 11 | 108 | 0 | 72 | 0% (0/70) | 3% (2/72) |
| matricula | 124 | 2 | 7 | 45 | 13 | 0 | 133 | 2% (2/126) | 5% (7/133) |
| cartorio | 105 | 0 | 17 | 46 | 23 | 0 | 122 | 0% (0/105) | 14% (17/122) |
| photos | 110 | 12 | 0 | 57 | 12 | 0 | 122 | 10% (12/122) | 0% (0/122) |

## Sources ranked by (wrong + missed) / (correct + wrong + missed)

| source | listings | correct | wrong | missed | unverifiable | share wrong or missed |
|---|---|---|---|---|---|---|
| Silva Leilões | 1 | 6 | 2 | 0 | 6 | 25% of 8 |
| Rymer Leilões | 6 | 59 | 8 | 2 | 8 | 14% of 69 |
| Portal Zuk | 6 | 67 | 0 | 11 | 6 | 14% of 78 |
| De Paula Leilões | 4 | 31 | 0 | 5 | 12 | 14% of 36 |
| Rafael Coutinho | 6 | 59 | 8 | 1 | 4 | 13% of 68 |
| Leilão Brasil | 6 | 56 | 5 | 3 | 11 | 12% of 64 |
| Gustavo Lourenço | 6 | 73 | 2 | 8 | 3 | 12% of 83 |
| Paulo Botelho | 6 | 77 | 2 | 8 | 0 | 11% of 87 |
| Schulmann Leilões | 6 | 63 | 2 | 6 | 8 | 11% of 71 |
| Destak Leilões | 6 | 67 | 6 | 1 | 6 | 9% of 74 |
| Rio Leilões | 6 | 59 | 1 | 5 | 25 | 9% of 65 |
| Biasi Leilões | 6 | 75 | 2 | 5 | 4 | 9% of 82 |
| Grupo Lance | 6 | 78 | 4 | 3 | 1 | 8% of 85 |
| Alexandre Costa Leilões | 1 | 13 | 1 | 0 | 0 | 7% of 14 |
| Franco Leilões | 6 | 83 | 0 | 6 | 18 | 7% of 89 |
| Mega Leilões | 6 | 74 | 1 | 3 | 6 | 5% of 78 |
| Sindicato dos Leiloeiros RJ | 6 | 83 | 0 | 4 | 1 | 5% of 87 |
| Mondaini Leilões | 6 | 64 | 3 | 0 | 8 | 4% of 67 |
| PW Leilões | 6 | 86 | 0 | 4 | 6 | 4% of 90 |
| Lance no Leilão | 6 | 73 | 2 | 1 | 3 | 4% of 76 |
| Fabiano Ayupp | 6 | 74 | 2 | 1 | 1 | 4% of 77 |
| Portella Leilões | 6 | 53 | 2 | 0 | 21 | 4% of 55 |
| Seu Imóvel BB | 6 | 73 | 1 | 1 | 0 | 3% of 75 |
| MV Leilões | 6 | 76 | 1 | 1 | 0 | 3% of 78 |
| Silas e Anderson Leiloeiros | 6 | 77 | 1 | 1 | 1 | 3% of 79 |
| Nakakogue Leilões | 6 | 51 | 1 | 0 | 42 | 2% of 52 |
| Sevidanes Leiloeira | 1 | 14 | 0 | 0 | 0 | 0% of 14 |
| Rodrigo Costa | 2 | 22 | 0 | 0 | 7 | 0% of 22 |
| Leilões JÁ | 1 | 14 | 0 | 0 | 0 | 0% of 14 |
| HD Leilões | 2 | 12 | 0 | 0 | 22 | 0% of 12 |
| Edgar Carvalho | 1 | 13 | 0 | 0 | 0 | 0% of 13 |

## Source by field

Each cell: wrong / missed / checked. A dot means nothing to check. At most 6 listings per auctioneer: this finds defects, it does not give a rate.

| source (listings) | price | price_round | rounds | appraisal | kind | city | neighbourhood | address | area_private | area_total | bedrooms | occupancy | debts | modality | seller | matricula | cartorio | photos |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Alexandre Costa Leilões (1) | 0/0/1 | 0/0/1 | **1/0/1** | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | . | 0/0/1 | . | . | 0/0/1 | 0/0/1 | . | 0/0/1 | 0/0/1 | 0/0/1 |
| Biasi Leilões (6) | 0/0/6 | 0/0/6 | 0/0/6 | . | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | **0/3/4** | **2/0/3** | 0/0/2 | 0/0/6 | . | 0/0/6 | **0/1/1** | 0/0/6 | **0/1/6** | 0/0/6 |
| De Paula Leilões (4) | 0/0/1 | 0/0/1 | . | 0/0/4 | 0/0/3 | 0/0/4 | **0/1/4** | **0/2/4** | . | 0/0/2 | . | 0/0/1 | 0/0/1 | 0/0/3 | . | **0/1/3** | **0/1/3** | 0/0/2 |
| Destak Leilões (6) | **2/0/4** | 0/0/4 | **2/0/4** | **2/0/6** | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/2 | **0/1/5** | . | 0/0/1 | . | 0/0/6 | . | 0/0/6 | 0/0/6 | 0/0/6 |
| Edgar Carvalho (1) | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | . | . | . | . | 0/0/1 | 0/0/1 | . | 0/0/1 | 0/0/1 | 0/0/1 |
| Fabiano Ayupp (6) | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/5 | 0/0/4 | 0/0/5 | **0/1/1** | **1/0/1** | . | 0/0/1 | 0/0/6 | 0/0/6 | . | 0/0/6 | 0/0/6 | **1/0/6** |
| Franco Leilões (6) | . | . | . | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/5 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | **0/6/6** | 0/0/6 |
| Grupo Lance (6) | **1/0/6** | 0/0/6 | **2/0/6** | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | . | 0/0/6 | 0/0/2 | . | **0/2/5** | 0/0/6 | . | **0/1/6** | 0/0/6 | **1/0/6** |
| Gustavo Lourenço (6) | 0/0/6 | 0/0/6 | 0/0/6 | **0/1/5** | **1/0/6** | 0/0/6 | 0/0/6 | 0/0/5 | **0/1/3** | 0/0/6 | 0/0/1 | 0/0/3 | **0/5/5** | 0/0/6 | . | **1/1/5** | 0/0/2 | 0/0/6 |
| HD Leilões (2) | . | . | . | . | 0/0/2 | 0/0/2 | . | 0/0/2 | . | . | . | . | . | 0/0/2 | . | 0/0/2 | 0/0/2 | . |
| Lance no Leilão (6) | 0/0/6 | 0/0/6 | 0/0/6 | . | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | . | **2/0/2** | . | **0/1/6** | . | 0/0/6 | 0/0/3 | 0/0/5 | 0/0/6 | 0/0/6 |
| Leilão Brasil (6) | 0/0/1 | 0/0/2 | 0/0/2 | **2/0/5** | 0/0/6 | 0/0/6 | 0/0/5 | 0/0/5 | 0/0/2 | **1/0/3** | 0/0/1 | . | **0/2/3** | 0/0/6 | . | **0/1/6** | 0/0/5 | **2/0/6** |
| Leilões JÁ (1) | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | . | 0/0/1 | . | . | 0/0/1 | 0/0/1 | . | 0/0/1 | 0/0/1 | 0/0/1 |
| MV Leilões (6) | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/5 | 0/0/6 | . | 0/0/1 | 0/0/1 | . | 0/0/6 | 0/0/6 | . | **1/0/6** | **0/1/5** | 0/0/6 |
| Mega Leilões (6) | 0/0/6 | 0/0/6 | 0/0/6 | . | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | . | **1/0/6** | . | 0/0/6 | **0/3/3** | 0/0/6 | 0/0/3 | 0/0/6 | 0/0/6 | . |
| Mondaini Leilões (6) | **1/0/6** | 0/0/6 | **2/0/6** | 0/0/3 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/1 | 0/0/3 | . | . | 0/0/3 | 0/0/6 | . | 0/0/3 | 0/0/3 | 0/0/3 |
| Nakakogue Leilões (6) | 0/0/2 | 0/0/2 | 0/0/2 | 0/0/6 | 0/0/5 | 0/0/6 | 0/0/2 | **1/0/2** | 0/0/2 | 0/0/2 | 0/0/1 | . | . | 0/0/2 | 0/0/6 | 0/0/6 | 0/0/6 | . |
| PW Leilões (6) | 0/0/5 | 0/0/5 | 0/0/5 | 0/0/5 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/5 | 0/0/6 | . | . | 0/0/5 | 0/0/6 | 0/0/6 | **0/4/6** | 0/0/6 |
| Paulo Botelho (6) | **1/0/6** | 0/0/6 | **1/0/6** | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/2 | 0/0/6 | 0/0/1 | **0/2/2** | **0/5/6** | 0/0/6 | . | 0/0/6 | **0/1/6** | 0/0/4 |
| Portal Zuk (6) | 0/0/6 | 0/0/6 | **0/6/6** | . | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | . | 0/0/6 | . | 0/0/6 | **0/5/5** | 0/0/1 | . | 0/0/6 | 0/0/6 | 0/0/6 |
| Portella Leilões (6) | 0/0/1 | 0/0/2 | 0/0/1 | 0/0/3 | **1/0/6** | 0/0/6 | 0/0/5 | 0/0/6 | 0/0/1 | 0/0/2 | . | 0/0/1 | 0/0/3 | **1/0/6** | . | 0/0/4 | 0/0/3 | 0/0/5 |
| Rafael Coutinho (6) | 0/0/6 | 0/0/6 | **1/0/3** | 0/0/2 | **1/0/6** | 0/0/6 | 0/0/6 | 0/0/6 | . | 0/0/4 | 0/0/2 | 0/0/3 | . | 0/0/4 | . | 0/0/4 | **0/1/4** | **6/0/6** |
| Rio Leilões (6) | 0/0/5 | 0/0/5 | **0/4/5** | 0/0/4 | 0/0/6 | 0/0/6 | 0/0/5 | 0/0/6 | 0/0/1 | 0/0/4 | 0/0/1 | 0/0/1 | **1/0/4** | **0/1/6** | . | 0/0/5 | 0/0/1 | . |
| Rodrigo Costa (2) | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/2 | 0/0/2 | 0/0/2 | 0/0/2 | 0/0/2 | 0/0/1 | . | 0/0/1 | . | 0/0/1 | 0/0/2 | . | 0/0/1 | 0/0/1 | 0/0/2 |
| Rymer Leilões (6) | 0/0/6 | **2/0/6** | **3/0/6** | **1/0/5** | **2/0/5** | 0/0/6 | 0/0/4 | 0/0/3 | 0/0/1 | 0/0/4 | . | . | 0/0/1 | 0/0/6 | . | **0/2/6** | 0/0/4 | 0/0/6 |
| Schulmann Leilões (6) | 0/0/5 | 0/0/5 | **1/0/5** | 0/0/1 | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/6 | **0/1/1** | 0/0/5 | 0/0/1 | **0/1/2** | **0/3/4** | 0/0/6 | **0/1/1** | 0/0/3 | 0/0/2 | **1/0/6** |
| Seu Imóvel BB (6) | 0/0/6 | 0/0/6 | 0/0/6 | . | **1/0/6** | 0/0/6 | 0/0/5 | 0/0/6 | . | . | . | 0/0/5 | . | 0/0/6 | 0/0/6 | 0/0/5 | **0/1/6** | 0/0/6 |
| Sevidanes Leiloeira (1) | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | . | 0/0/1 | . | . | 0/0/1 | 0/0/1 | . | 0/0/1 | 0/0/1 | 0/0/1 |
| Silas e Anderson Leiloeiros (6) | 0/0/6 | 0/0/6 | 0/0/6 | 0/0/4 | 0/0/6 | 0/0/6 | 0/0/5 | 0/0/5 | 0/0/3 | **1/0/4** | 0/0/1 | 0/0/3 | **0/1/5** | 0/0/5 | . | 0/0/4 | 0/0/4 | 0/0/6 |
| Silva Leilões (1) | . | . | . | . | 0/0/1 | 0/0/1 | 0/0/1 | 0/0/1 | . | **1/0/1** | . | . | . | . | . | 0/0/1 | 0/0/1 | **1/0/1** |
| Sindicato dos Leiloeiros RJ (6) | 0/0/6 | 0/0/6 | **0/1/6** | 0/0/6 | 0/0/6 | 0/0/6 | **0/1/6** | 0/0/6 | 0/0/3 | 0/0/6 | 0/0/1 | 0/0/1 | 0/0/5 | 0/0/6 | . | **0/1/6** | **0/1/6** | 0/0/5 |
| Caixa (40) | 0/0/40 | 0/0/40 | 0/0/40 | 0/0/40 | 0/0/40 | 0/0/40 | 0/0/40 | 0/0/40 | 0/0/38 | 0/0/34 | 0/0/35 | . | . | 0/0/6 | 0/0/40 | . | . | . |

## Every confirmed wrong value

| listing | source | field | ours | page | note / likely cause |
|---|---|---|---|---|---|
| 6b31b3136054 | Nakakogue Leilões | address | AVENIDA DOS DEMOCRAT ICOS N. 1913 APTO. 1111, BL 02 | Avenida dos Democraticos, 1913 | Line wrap inside the word kept as a space |
| 69035c643da4 | Destak Leilões | appraisal | 338666.99 | 334012.17 | page and sum of the three edital appraisals give 334012.17 |
| f42dfb3384cf | Destak Leilões | appraisal | 253938.84 | 253128.83 | page 'Avaliação' and edital give 253.128,83; likely listing-card value |
| 1eb2108bf616 | Leilão Brasil | appraisal | 83529.51 | 584706.58 total | one plot's appraisal against prices for all seven plots |
| 29e5fe1b4439 | Leilão Brasil | appraisal | 308000 | 2521000 total | one unit's appraisal against whole-lot prices |
| 3cb8777d1b85 | Rymer Leilões | appraisal | 4500000 | 6000000 | ours equals the minimum; probably from the merged source |
| 451b8fb3a868 | Biasi Leilões | area_total | 41.38 | 73.02 headline; 41.38 is private | 41,38 is labelled exclusive built (private) area |
| adc1eecd8cc5 | Biasi Leilões | area_total | 525 | 525 is the land lot; 96 headline | Land lot area (half fraction) filed as total |
| d4e706ba988f | Fabiano Ayupp | area_total | 20015 | land 20015 | land area copied into area_total |
| 138c0bdcd5d5 | Lance no Leilão | area_total | 259 | 259 is a public passage easement | easement area taken as property area |
| c815f74a5b32 | Lance no Leilão | area_total | 390 | 390 is only the area leased to the bank | partial leased area taken as total; whole building is sold |
| 1eb2108bf616 | Leilão Brasil | area_total | 300 | 300 per land plot, 7 plots | land area in area_total, and only one of seven plots |
| 0c909940cdf7 | Mega Leilões | area_total | 149.69 | 149.69 is permitted construction; land 180 | Permitted-construction limit taken as area of an empty plot |
| fa9a0aae9772 | Silas e Anderson Leiloeiros | area_total | 612 | 612 land | land area placed in area_total |
| cfd71147a001 | Silva Leilões | area_total | 413.8 | 413,80 land | land area copied into area_total (Rafael Coutinho calls it área total) |
| d2bab0f4e520 | Rio Leilões | debts | iptu=parcial | iptu=vendedor | IPTU is sub-rogated; 'parcial' perhaps from other boilerplate |
| 364a8c9e03ae | Gustavo Lourenço | kind | outro | comercial | sobreloja comercial published as outro |
| 2a0d9ad71b2a | Portella Leilões | kind | outro | comercial | commercial floor classed as outro |
| 289f2773f68b | Rafael Coutinho | kind | apartamento | casa (prédio de dois pavimentos) | whole two-storey building, not a flat; kind misclassified |
| 5a79c13b1f4e | Rymer Leilões | kind | terreno | built property on land | 642 m² building published as bare land |
| c16845948d5b | Rymer Leilões | kind | comercial | apartamento | mixed-use building name led to comercial |
| 6643bbf2a463 | Seu Imóvel BB | kind | comercial | casa | word Prédio mapped to comercial |
| cc5d498ca2bd | Gustavo Lourenço | matricula | 47069 | 47069-A | suffix dropped; 47069 is the superseded registration |
| 7bfa46116386 | MV Leilões | matricula | 93978 | 93978-A | suffix -A dropped, probably by number parsing |
| 8e3f50afa6fe | Portella Leilões | modality | extrajudicial | judicial (Comprei/PGFN) | direct sale treated as extrajudicial |
| d4e706ba988f | Fabiano Ayupp | photos | 1 | court logo | sheet: the TJERJ court logo, not the property |
| a3198a1c6458 | Grupo Lance | photos | 4 | shop photos | sheet: lead image is another auctioneer's LEILÃO JUDICIAL banner over an aerial view; the next two show the shop |
| 12c852209db2 | Leilão Brasil | photos | 1 photo | no lot picture | picture is the Leilão Brasil logo placeholder |
| cfbdd0d1b4a9 | Leilão Brasil | photos | 1 photo | map only | picture is an aerial map screenshot with an address pin |
| 01b3ed9f7002 | Rafael Coutinho | photos | 1 photo | None | sheet shows a satellite aerial with auction text banner, not the property |
| 289f2773f68b | Rafael Coutinho | photos | 3 photos | None | sheet shows a multi-storey block street view, a map and a satellite banner; lot is two-storey |
| 9082862d5a2a | Rafael Coutinho | photos | 1 photo | None | sheet shows a satellite aerial with sale text banner, not the property |
| b7161113382b | Rafael Coutinho | photos | 1 photo | None | sheet shows a satellite aerial with sale text banner, not the property |
| beac39d977f4 | Rafael Coutinho | photos | 1 photo | None | sheet shows a satellite aerial with auction text banner, not the lot |
| ca94aa0db122 | Rafael Coutinho | photos | 1 photo | None | sheet shows a satellite aerial with auction text banner, not the property |
| d3898267c781 | Schulmann Leilões | photos | 6 photos | building photos | first picture is an auctioneer promo banner (aerial map with text); merged gallery not filtered |
| cfd71147a001 | Silva Leilões | photos | 5 photos | galpão photo | first sheet image is an auctioneer LEILÃO JUDICIAL banner over an aerial view; next two show the galpão |
| 69035c643da4 | Destak Leilões | price | 169333.5 | 167006.09 | page shows 334.012,17; 50% differs from ours; likely stale listing value |
| f42dfb3384cf | Destak Leilões | price | 126969.42 | 126564.42 | page and edital appraisal 253.128,83; 50% differs from ours |
| a3198a1c6458 | Grupo Lance | price | 450000 | 300000 | SOURCE CONFLICT (value matches another merged source): Grupo Lance page lowest open round is 300000; ours taken from merged other-auctioneer source (not readable) |
| b7d0dd7c5052 | Mondaini Leilões | price | 7927999.8 | 7910596.52 | SOURCE CONFLICT (value matches another merged source): listed page differs; likely value from merged auctioneer not in dossier |
| e2511a1d3cc2 | Paulo Botelho | price | 1800000 | 1800000 (MV) | SOURCE CONFLICT (value matches another merged source): the listed page's 2nd round is 2.250.000; ours 1.800.000 is another auctioneer's, under another court case |
| 190307c6cb7c | Rymer Leilões | price_round | 1 | 2 | first proposal phase ended in October |
| 5d028ac53248 | Rymer Leilões | price_round | 1 | 2 | first phase ended in May |
| 6e78aeeab326 | Alexandre Costa Leilões | rounds | 1:17/02 14:00=4000000; 2:no date=4000000 | Portella/Paulo Botelho 14:00 | SOURCE CONFLICT (value matches another merged source): listed page closes 17/02 17:00; ours 14:00 plus an undated second round |
| 69035c643da4 | Destak Leilões | rounds | 1:2027-02-01 16:00=338666.99;2:2027-02-04 16:00=169333.5 | 1=334012.17;2=167006.09 | dates match; minimums derive from 338666.99, page shows 334012.17 |
| f42dfb3384cf | Destak Leilões | rounds | 1:2027-01-26 15:00=253938.84;2:2027-02-16 15:00=126969.42 | 1=253128.83;2=126564.42 | closing dates match; minimums do not |
| 21179f0b6869 | Grupo Lance | rounds | 1:2027-05-23 10:00=8000000; 2:2027-05-23 08:00=8000000 | one closing 2027-05-23 10:00=8000000 | page shows a single closing; ours adds a round 2 at 08:00, apparently from the 'Termina em' time |
| a3198a1c6458 | Grupo Lance | rounds | 1:2026-12-14 08:00=600000; 2:2027-01-14 08:00=450000 | 1:2026-12-28 08:00=600000; 2:2027-01-27 08:00=300000 | SOURCE CONFLICT (value matches another merged source): cross-source merge published the other source's schedule |
| 99326ac8f362 | Mondaini Leilões | rounds | 1:2027-01-21 15:00=890000;2:2027-01-25 15:00=445000 | 25/01=890000; 27/01=445000 | ours shows opening dates; page and edital close 25/01 and 27/01 |
| b7d0dd7c5052 | Mondaini Leilões | rounds | 1:2027-01-22 15:00=13213333;2:2027-02-15 15:00=7927999.8 | 1=13184327.53;2=7910596.52 | SOURCE CONFLICT (value matches another merged source): dates match; minimums differ (merged source) |
| e2511a1d3cc2 | Paulo Botelho | rounds | 1:15/02 11:00=4500000; 2:16/02 11:00=1800000 | same (MV page) | SOURCE CONFLICT (value matches another merged source): the listed page has 15-22/02 and 22-23/02; ours 15/02 and 16/02 come from another auctioneer, under another court case |
| 289f2773f68b | Rafael Coutinho | rounds | 1:2027-01-02 08:00=520000;2:2027-02-03 08:00=260000 | 04/01/2027 08h00 | SOURCE CONFLICT (value matches another merged source): ours 02/01 differs from page; likely merged Grupo Lance date |
| 190307c6cb7c | Rymer Leilões | rounds | 1:2027-08-14 23:59=450000; 2:(no date)=450000 | 1:2026-10-24 08:00; 2:2027-08-14 | second-phase date labelled round 1, first phase date dropped |
| 3cb8777d1b85 | Rymer Leilões | rounds | 1:2027-01-01 23:59=4500000 | no date (Em Breve) | placeholder date published |
| 5d028ac53248 | Rymer Leilões | rounds | 1:2027-01-30 23:59=100000; 2:2027-01-30 08:00=100000 | 1:2026-05-02 08:00; 2:2027-01-30 | two rounds built on the second-phase date |
| 066889f7f0c4 | Schulmann Leilões | rounds | 1:2027-02-04 11:30=318000; 2:2027-02-04 11:30=318000 | 1:2027-01-28 11:10-11:30; 2:2027-02-04 | round 1 given the end of the header range (04/02) instead of 28/01 |


# Second check: the new sources


Sample: 34 listings x 18 fields = 612 rows. Leiloeiro Público (LP) 15 of 121, Sold 8 of 31, D1Lance 6 of 16,
Ricart 2, Fábio 2, Alexandro 1. LeilãoVip (43 listings, 31 linked first) is unmeasured: nothing was requested from it.
Same rules as the first check. Every verdict was typed one by one with a verbatim quote; no defaults. One judge, no independent second judge.
Rates: wrong = wrong/(correct+wrong); missed = missed/(correct+wrong+missed). Unverifiable is never counted correct.
**Every per-source figure rests on a small sample** (at most 15 listings).

| source | rows | correct | wrong | missed | absent | unverifiable | wrong rate | miss rate |
|---|---|---|---|---|---|---|---|---|
| all | 612 | 416 | 22 | 19 | 143 | 12 | 22/438 | 19/457 |
| Leiloeiro Público | 270 | 179 | 15 | 7 | 66 | 3 | 15/194 | 7/201 |
| Sold | 144 | 104 | 2 | 5 | 33 | 0 | 2/106 | 5/111 |
| D1Lance | 108 | 76 | 1 | 6 | 24 | 1 | 1/77 | 6/83 |
| Fábio | 36 | 21 | 2 | 1 | 7 | 5 | 2/23 | 1/24 |
| Ricart | 36 | 26 | 2 | 0 | 5 | 3 | 2/28 | 0/28 |
| Alexandro | 18 | 10 | 0 | 0 | 8 | 0 | 0/10 | 0/10 |

| field | wrong | missed |
|---|---|---|
| price / price_round | 1/34 each | 0/34 |
| rounds | 16/32 | 2/34 |
| debts | 1/12 | 8/20 |
| cartorio | 0/24 | 4/28 |
| matricula | 0/29 | 2/31 |
| neighbourhood | 0/28 | 2/30 |
| occupancy | 0/15 | 1/16 |
| area_total | 1/21 | 0/21 |
| photos | 2/32 | 0/32 |
| appraisal, kind, city, address, area_private, bedrooms, modality, seller | 0 | 0 |

9 of the 16 wrong `rounds` are only the placeholder date (below). The page does print it; it is counted wrong because we show it as
the sale date. Without that judgement: rounds 7/32, all fields 13/438.

### Leiloeiro Público questions
**28/12/2026 is not a closing date. It is a rolling reference date** (PGFN "Comprei" direct sale, venda 22.190).
- Page: "Data: | Até 28/12/2026". Terms on the same page: "As datas descritas para Compra ou Proposta(s) são referenciais e poderão
  sofrer alterações sem prévios avisos, prevalecendo sempre as datas vigentes na Plataforma Comprei PGFN".
- Archived copies of lot pages (web.archive.org) always showed a date 0-3 days after the capture: captured 30/04/2025 "Até 30/04/2025";
  09/10/2025 "11/10/2025"; 18/11/2025 "21/11/2025"; 15/01/2026 "16/01/2026"; 18/04/2026 "20/04/2026"; 09/06/2026 "10/06/2026".
  Six captures of four lots.
- The edital gives no sale date; it says a good stays on Comprei for at most 360 days, and in the first 30 days of proposals nothing
  below appraisal closes.
- In the data: 112 of 121 LP listings carry 2026-12-28 (71 as their only date, 41 with a second round added from another site).
- **judicial + venda_direta is right**: page header "22.190 (Judicial; Venda Direta; Online)".
- **The page speaks of no rounds.** It has one "Proposta Mínima". `price_round 1` was counted correct only as "the only price".
- Statuses differ: several pages say "Instruir" instead of "Em Venda Direta (aberto na Plataforma Comprei)" (e.g. a235a660ea4f).
  Whether those accept offers yet could not be checked: comprei.pgfn.gov.br needs JavaScript.

### Listings on two or more sites
- Sample (13 multi-site): price agrees with the first link 13/13; date agrees 12/13. 6e78aeeab326 shows 17/02 14:00, the first link
  has 18/02 (proposals run 17/02 to 18/02).
- Agreeing on the headline is not the whole story: 5 LP-first listings and d3898267c781 also show a "round 2" taken from another
  site's closing date, which the first link does not mention.
- Whole data set, stored values only (pages not opened): 433 multi-site listings. 101 of the 118 that link Caixa first show a price
  lower than the one stored for Caixa (the other site's second round; Caixa's record has only one price). 6 show a date the first
  link's record does not have.

### Photos (lead plus up to two more viewed)
- No lead picture is a bare banner or logo.
- All 14 sampled LP Comprei listings, and d3898267c781, lead with a real street or site picture under a large auctioneer promo
  overlay (logo, name, slogan) covering the middle. Marked illustrative by the source. Counted correct.
- Lead is a satellite map, counted wrong: 5d028ac53248 (labelled map), 9c3e5aed4de1 (file name contains "mapa_lote").
- 403eda1c4a41: annotated aerial view; its second photo link is dead.

### Systematic bugs
1. Placeholder date as sale date. bc861cca13fb: "Até 28/12/2026".
2. Another site's closing date added as round 2. 588669d9aec1: our 01/08/2027 comes from the second site; the LP page has no rounds.
3. D1Lance debts never read, 6/6. d763a197c5ae: "os débitos do imóvel são do comprador"; f51ba0b6fc77: "o imóvel é vendido livre de
   débitos". In the data 13 of 16 D1Lance listings have no debts.
4. LP matrícula with a letter suffix drops matrícula and registry office, 2/15. 5660c5c2ea45: "Matrícula | 36524-A";
   42e069b52f8f: "238272BB".
5. Sold second praça dropped. 3f2a654398a2: "Fechamento: 08/jan/2027 ... R$ 159.938,36"; we show R$ 319.876,72, round 1.
6. Registry office under "RGI:" or "Cartório:" on Sold not read (3f2a654398a2, becc55b58dfd). becc55b58dfd also lacks occupancy
   although the page says "Status da Ocupação: OCUPADO".

### Other findings
- a42c35f12670 (Fábio): condo debt is inverted. We say the seller pays; edital: "Eventuais dívidas relativas a cotas condominiais
  não se sub-rogam no preço". Serious, one case.
- a42c35f12670 also lists four direct-sale cycles (07/01, 08/01, 25/01, 10/02); we show one.
- 403eda1c4a41: buyer pays IPTU and condo ("despesas propter rem ... responsabilidade exclusiva do COMPRADOR"); field empty.
- 57dc4327214a: page says "Metragem construída 122", our 112 is the edital's figure.
- d3898267c781: the Ricart page shows appraisal 8.500.000,00 and closing 14/05/2027; the first link shows 1.700.000,00.
- LP debts (not counted as misses, the page text names no IPTU): the Comprei edital says IPTU and condo are paid out of the price,
  but only 3 of 14 sampled listings show it.
- Four Sold "Tomada de preço" lots carry a lower `currentMinBid` in the site's data than the price shown (e.g. 01b56612af35:
  200.000 vs 250.000). We match the displayed price field; what the lower number means was not established.

### Not checked
- LeilãoVip: all of it, including LeilãoVip-hosted photos on merged listings.
- Fábio lot pages (lot data sits in a database that robots.txt disallows): judged from the auction API, edital and matrícula;
  a42c35f12670 photos refused (host's robots.txt).
- Comprei platform pages (JavaScript only). Sold matrícula attachments were not opened.
- Sold is a JavaScript site: judged from its public offer API, not the rendered page.
- alexandroleiloeiro, ricartleiloes, fabioleiloes and d1lance have robots.txt rules against named AI crawlers; the project's client
  ignores AI-only rules by the owner's documented decision.

Scripts, verdict sources and page cache: `new/`. The cache holds raw pages that contain personal data; delete it when done.

## Third check: after the fixes

80 open auctioneer listings, drawn at random (seed 20261224, at most 6 per source) from those no earlier check or fix had touched. Data of 24 Dec 2026, 11:59 UTC. Same method and rules as the first check; case number and legal warnings are new fields.

Wrong: 28 of 1,013 values (2.8%) on the 18 fields of the first check. Missed though the page states it: 49 of 1,062 (4.6%); counting notices too, 67 of 1,080 (6.2%). 80 values could not be verified. 

The first count was 34 (3.4%). A later review reopened the source pages of 9672c0ec5e8e and 6417bde36c30 (Sold) and 9c6f4375cca6 (Rio Leilões) and found our price and rounds right: the lower Sold figures appear only in the site's internal data, and the Rio figure belongs to another lot. The tables below include that correction. Only disputed errors were reopened, so the rate may be slightly optimistic.

A second AI reader rechecked every wrong value and 15% of the right ones without seeing the first verdict: 152 of 152 right and 26 of 32 wrong agreed. The coordinating reader changed 13 verdicts afterwards. Missed values were not rechecked. No person reviewed the results.

### Per field
| field | correct | wrong | wrong rate | missed (page) | missed (notice only) | unverifiable | absent |
|---|---|---|---|---|---|---|---|
| price | 71 | 2 | 3% of 73 | 0 | 0 | 5 | 2 |
| price_round | 77 | 0 | 0% of 77 | 0 | 0 | 1 | 2 |
| rounds | 63 | 3 | 5% of 66 | 5 | 0 | 8 | 1 |
| appraisal | 45 | 0 | 0% of 45 | 2 | 0 | 12 | 21 |
| kind | 75 | 3 | 4% of 78 | 0 | 0 | 2 | 0 |
| city | 78 | 1 | 1% of 79 | 0 | 1 | 0 | 0 |
| neighbourhood | 72 | 1 | 1% of 73 | 4 | 1 | 1 | 1 |
| address | 73 | 4 | 5% of 77 | 0 | 0 | 1 | 2 |
| area_private | 23 | 1 | 4% of 24 | 5 | 0 | 1 | 50 |
| area_total | 46 | 2 | 4% of 48 | 0 | 0 | 1 | 31 |
| bedrooms | 11 | 1 | 8% of 12 | 2 | 0 | 2 | 64 |
| occupancy | 42 | 0 | 0% of 42 | 1 | 2 | 0 | 35 |
| debts | 43 | 1 | 2% of 44 | 4 | 11 | 13 | 8 |
| modality | 59 | 0 | 0% of 59 | 9 | 0 | 2 | 10 |
| seller | 35 | 0 | 0% of 35 | 6 | 1 | 3 | 35 |
| matricula | 69 | 1 | 1% of 70 | 3 | 0 | 2 | 5 |
| cartorio | 55 | 1 | 2% of 56 | 8 | 2 | 2 | 12 |
| photos | 48 | 7 | 13% of 55 | 0 | 0 | 24 | 1 |
| case_number | 31 | 1 | 3% of 32 | 1 | 0 | 5 | 42 |
| flags | 6 | 0 | 0% of 6 | 5 | 5 | 29 | 35 |

### Per source
| source | listings | wrong | missed | unverifiable | wrong+missed share |
|---|---|---|---|---|---|
| Sindicato dos Leiloeiros RJ | 1 | 4 | 1 | 0 | 35.7% of 14 |
| MV Leilões | 1 | 1 | 4 | 0 | 31.2% of 16 |
| Destak Leilões | 1 | 0 | 3 | 5 | 30.0% of 10 |
| D1Lance | 2 | 4 | 1 | 2 | 20.0% of 25 |
| Rio Leilões | 5 | 0 | 10 | 6 | 14.1% of 71 |
| Leilão Brasil | 5 | 1 | 9 | 4 | 14.7% of 68 |
| Fabiano Ayupp | 4 | 1 | 7 | 1 | 13.1% of 61 |
| LeilãoVip | 6 | 1 | 8 | 15 | 11.0% of 82 |
| Portal Zuk | 6 | 2 | 7 | 14 | 10.7% of 84 |
| Sold | 5 | 0 | 3 | 6 | 4.5% of 67 |
| Rafael Coutinho | 6 | 5 | 1 | 24 | 9.1% of 66 |
| Biasi Leilões | 1 | 0 | 1 | 0 | 7.7% of 13 |
| Nakakogue Leilões | 6 | 0 | 7 | 6 | 7.5% of 93 |
| Seu Imóvel BB | 2 | 1 | 1 | 4 | 7.4% of 27 |
| Mega Leilões | 6 | 2 | 4 | 10 | 7.1% of 85 |
| Franco Leilões | 6 | 2 | 5 | 0 | 6.7% of 105 |
| Leiloeiro Público | 6 | 1 | 5 | 0 | 6.6% of 91 |
| Paulo Botelho | 6 | 4 | 0 | 1 | 4.3% of 92 |
| Silas e Anderson Leiloeiros | 3 | 0 | 1 | 12 | 3.2% of 31 |
| Portella Leilões | 2 | 0 | 0 | 4 | 0.0% of 28 |
