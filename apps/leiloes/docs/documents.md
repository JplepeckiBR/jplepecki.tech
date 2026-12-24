# Reading editais and matrículas

`screener/documents.py` opens the documents a listing links to and fills fields the listing page left empty.
No paid API and no language model: poppler, Tesseract and regular expressions.

## Method

1. **Download** `edital_url` (the notice) and `registry_url` (the matrícula) with the shared polite client:
   3 s per host, robots.txt respected. Some "editais" are web pages rather than PDFs; their text is read directly.
2. **Text** with `pdftotext`. A page with fewer than 40 words of three letters or more, or without ordinary
   Portuguese words, is rendered with `pdftoppm` and read by Tesseract (`por`). `ocrmypdf` is not needed.
3. **Find the lot.** When a document covers several properties, only the passage matching this listing's street,
   number, unit or matrícula is used. No clear match means no property fields.
4. **Extract** with rules. Two different values for one field, or a conditional sentence
   ("caso esteja ocupado"), mean the field stays empty.
5. **Fill** empty fields only, marked `edital` or `matricula` in `origin`.

### Cache and limits

- `urls.json` maps a hash of each URL to the hash of its content; `fields/<hash>-v<N>.json` holds the extracted
  values. No text, file or name of a person is stored. Keep the directory between CI runs.
- Documents are fetched without the shared client's page cache, so no copy stays on disk.
- A document is downloaded again after 7 days, or when a new listing points to it. Raise `VERSION` after changing rules.
- Each run stops at `LEILOES_DOC_SECONDS` (1200) and `LEILOES_DOC_OCR_PAGES` (250). High-end neighbourhoods and
  unread documents go first; the rest waits for the next run.
- One PDF: at most 60 MB, 60 pages read and 16 pages OCRed (start and end of a long file), with a timeout per command.
- CI needs `poppler-utils`, `tesseract-ocr` and `tesseract-ocr-por`. Without them the PDFs are skipped, not failed.

## Accuracy

Ground truth is in `tests/documents_truth.json`. It was written by separate Claude Sonnet agents that read each
document (page images for scans) without seeing the extractor's code or output. It is not a lawyer's review, and
nobody re-checked the values that agreed.

- **First sample** (32 documents: 12 PDF notices, 12 web notices, 8 scanned matrículas), set aside before the
  rules were written. 9 of them needed OCR.
- **Second sample** (24 documents: 7, 7 and 10), labelled after the fixes. The rules were developed looking at the
  output on these documents, but without labels, so it is less independent than the first measurement.

Each cell is correct / wrong / missed.

| Field | First sample, first measurement | First sample, after fixes | Second sample, after fixes |
|---|---|---|---|
| `matricula` | 25 / 0 / 7 | 27 / 0 / 5 | 22 / 0 / 2 |
| `cartorio` | 22 / 0 / 10 | 24 / 0 / 8 | 18 / 0 / 6 |
| `date_1` | 14 / 1 / 9 | 20 / 0 / 4 | 13 / 0 / 1 |
| `date_2` | 14 / 1 / 9 | 20 / 0 / 4 | 14 / 0 / 0 |
| `price_1` | 12 / 0 / 12 | 15 / 0 / 9 | 7 / 0 / 7 |
| `price_2` | 10 / 0 / 10 | 13 / 0 / 7 | 6 / 0 / 4 |
| `appraisal` | 13 / 0 / 11 | 16 / 0 / 8 | 8 / 0 / 6 |
| `case_number` | 24 / 0 / 0 | 24 / 0 / 0 | 14 / 0 / 0 |
| `commission` | 15 / 1 / 8 | 22 / 0 / 1 | 14 / 0 / 0 |
| `debt_iptu` | 20 / 0 / 4 | 24 / 0 / 0 | 14 / 0 / 0 |
| `debt_condo` | 20 / 0 / 4 | 24 / 0 / 0 | 13 / 0 / 1 |
| `debt_iptu_amount` | 13 / 0 / 4 | 15 / 0 / 2 | 6 / 0 / 3 |
| `debt_condo_amount` | 7 / 0 / 1 | 7 / 0 / 1 | 4 / 0 / 2 |
| `area_private` | 7 / 0 / 12 | 8 / 0 / 11 | 5 / 0 / 4 |
| `parking` | 8 / 0 / 7 | 8 / 0 / 7 | 2 / 0 / 4 |
| `occupancy` | 3 / 0 / 6 | 4 / 0 / 5 | none stated |
| `bedrooms` | 3 / 0 / 2 | 3 / 0 / 2 | 2 / 0 / 1 |
| `suites` | 0 / 0 / 2 | 0 / 0 / 2 | 0 / 0 / 1 |
| `cep` | 1 / 0 / 1 | 1 / 0 / 1 | 1 / 0 / 0 |
| `area_land` | 0 / 0 / 1 | 0 / 0 / 1 | 0 / 0 / 1 |
| `area_total` | none stated | none stated | 0 / 0 / 1 |
| **All** | **231 / 3 / 120** | **275 / 0 / 78** | **163 / 0 / 44** |
| **Right when filled** | **98.7%** | 100% | 100% |
| **Share of stated values found** | **65%** | 78% | 79% |

- The honest figure for unseen documents is the first column. The 100% columns come after the errors were seen.
- The second sample's first scoring was 162 / 3 / 43 (98.2%): an amount with one decimal digit, suites listed
  floor by floor, and a fire-brigade address taken as the property's CEP. All three are fixed.
- "Parking: 0" in the truth is not counted, because the data contract never stores 0.
- Many misses are deliberate: several properties in one file, or conflicting values.

## OCR

| Kind | Documents | Needed OCR | Average time |
|---|---|---|---|
| Web notice | 44 | 0 | under 0.1 s |
| PDF notice | 41 | 2 (one page each) | under 0.1 s without OCR, about 1 s with |
| Scanned matrícula | 49 | 48 (314 pages) | 6 s, at most 17 s |

Times are wall clock on a 24-thread desktop using 4 OCR processes, about 1 s per page; a CI runner will likely be
slower. Downloads add at least 3 s per file. A cold run over the 141 readable documents linked from the old
state-wide snapshot took 5 minutes 21 seconds without network (346 pages); a second run took no measurable time.

**No Hugging Face model was tested.** In all 18 labelled certificates that state a matrícula number, Tesseract's
text contained it, so the misses come from cautious rules, not from OCR. Old typed or handwritten pages do read
badly, but the fields taken from certificates are on the printed header and description.

## What it added

On the snapshot's 114 open listings with a readable document, 104 gained at least one field:
matrícula 94, case number 92, who pays IPTU 90 and condomínio 87, commission 87, cartório 85, IPTU debt 56,
private area 34, 1st and 2nd minimum 25 each, appraisal 23, condomínio debt 22, parking 20, bedrooms 13,
CEP 5, suites 5, occupancy 4, land area 2, financing 1.

## Errors found by the pre-launch review (extractor version 2)

All 265 values marked `edital` or `matricula` in the published `leiloes.json` were recomputed; amounts, areas,
occupancy, financing, who-pays wording and matrícula/cartório agreement were compared with the document text.
Five were wrong, none in the hand-labelled samples:

- IPTU debt that was the fire-brigade fee (1).
- IPTU and condomínio debts of the neighbouring flat in a two-lot notice (2).
- A 12,625 m² plot taken as a flat's private area (1).
- "No financing" read from the debtor's own purchase contract (1).

The review's 84 parking spaces did not have a document origin: they came from the scrapers' text parsing.

Version 2 also reports sales of a share or of rights only (`share`, `flags: fracao, direitos`) and rejects more
than six parking spaces per unit.

## Postcodes, repeated values and new auctioneers (extractor version 3)

The auctioneer's office postcode had been read as the property's on 44 Paulo Botelho listings. A postcode is now
taken only when it follows the property's own street and number. Every document-derived field was then searched for
values repeated across unrelated listings of one source, which also found:

- Sale-terms boilerplate read as a yes or no on financing or FGTS (Caixa, PW and Nakakogue notices).
- A R$ 10,000 cap on the auctioneer's expenses read as the appraisal (2).
- The parent matrícula of a subdivision given to each lot in it (4).

A random 30 of the 676 values extracted from auctioneers outside the earlier samples were then checked by the
assistant that wrote the fix (not by a separate labeller). Rafael Coutinho's documents are disallowed by its
robots.txt, so none were read.

| Sample | Values checked | Right | Wrong |
|---|---|---|---|
| Paulo Botelho, Rio, Grupo Lance, Biasi, Schulmann, Silas e Anderson; first check | 30 | 25 | 5 |

The five: the second auction date given as the first; a neighbour's matrícula; two bedroom counts that left out a
suite listed separately; and an IPTU figure that covered only instalments not yet due. All five are now left empty
or read correctly; that is not a fresh measurement. Expect some errors like these in values from new auctioneers.
On the two hand-labelled samples, version 3 scores 280 right, 0 wrong, 73 missed and 165 right, 0 wrong, 42 missed
(sharing flags, which were not labelled, are not counted).

## Copies of the matrícula (extractor version 11)

`screener/registry_copy.py`. Never published again and never stored: only the page number, the day it was issued and the
kind of each burden leave this step. A copy names owners and debtors, so the page links to the seller's own file.

- **Issue date:** only in words a registry uses for the copy itself ("Data da Certidão", the ONR stamp "Solicitado por … Data",
  "certidão emitida em"). If anything on the copy is dated later, the day is left out. It is also left out when the copy
  shows neither the ad's street nor its matrícula number.
- **Copy inside a notice:** pages after the first with a registry header, closing words and no word of a sale's terms; one
  matrícula only. In a notice of several lots, the notice must give this lot the same number.
- **Burdens in the notice:** an entry number followed at once by its kind ("R-5 – Hipoteca"). Left out when any sentence about it
  speaks of lifting or absence.

Measured on 24 Dec 2026 on every document we may read: 320 separate copies, 184 PDF notices.
**No notice had the matrícula attached inside it** (0 of 184), so that path is tested on invented text only. 44 of 184
cite burdens with an entry number that we show; 133 mention burdens otherwise, or in words too doubtful to show. An issue date was found on 216 of 317 copies that
match their listing (68%); 202 of the 216 were over 30 days old.

A scan that a registry stamped has a little real text on each page. It used to pass for a readable page; now a page
mostly covered by a picture and with few words is read by OCR too, and the stamp's text is kept.

**Laudos** (`report_url`, only on Suporte Leilões) are not exported and were not searched for copies.

## Limits

- Area, bedrooms and occupancy are often only in the appraiser's report in free prose, or not stated at all.
- Certificates give the matrícula, cartório and sometimes parking. Their history of owners, mortgages and
  attachments is deliberately not read into any field. **Read the matrícula before bidding.**
- "Vendedor" for debts means the notice says they come out of the price (art. 130 CTN, art. 908 CPC), not that a
  seller has already paid them. Courts do not always apply this as written.
- Mega Leilões' document server disallows robots, so its documents are not read.
- Caixa and bank documents were not in the snapshot and are not measured.
- A round given as an opening and closing window is dated by its closing. If a scraper used the opening day, the
  document's dates and minimums are not applied.
