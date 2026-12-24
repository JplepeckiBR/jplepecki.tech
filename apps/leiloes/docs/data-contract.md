# Data contract

The single agreement between scrapers, pipeline, return estimate and page.

## Flow

1. A scraper returns `list[Listing]` (`screener/models.py`): one per lot on one source, open or recently closed.
2. `documents` reads linked PDFs and fills fields that are still empty.
3. `dedupe` merges listings of the same property into one record.
4. `market` attaches a reference price per m².
5. `export` writes `leiloes.json` (open), `leiloes-passados.json` (finished) and `cobertura.json` (metrics per run).
   A last step, `history`, compares it with the previous run and writes `mudancas.json`.
6. The page computes the return in the browser (`src/lib/leiloes/estimate.ts`), because every assumption is a setting.

## Rules

- **Unknown stays unknown.** Leave the field out. Never fill in a guess, and never use 0 for "not stated".
- **Provenance.** `Listing.origin[field]` is `anuncio`, `edital`, `matricula`, `laudo`, `predio` (another listing in the building) or `calculado`.
- **No personal data.** Never export names, CPF or contacts of debtors, owners or occupants, nor raw text
  that may hold them. Case number, matrícula number and company names (bank, auctioneer) are fine.
- **Links** are exported only when they start with `https://` or `http://`. Photos are links, never copies.
- **Blocked sources** (403, CAPTCHA, login, or a robots.txt rule that covers us) are skipped and logged.

## One record in `leiloes.json`

Top level: `updated` (ISO, UTC), `caixa_date` (`YYYY-MM-DD`), `sources` (`[{name, ok, count, note}]`), `listings`.
Any field may be absent except `id`, `kind`, `sources`. Money is a number in reais, areas are m²,
percentages are plain numbers (5 means 5%), dates are `YYYY-MM-DD` or `YYYY-MM-DD HH:MM`, São Paulo time.

| Field | Meaning |
|---|---|
| `id` | Stable 12-character hash; survives refreshes |
| `kind` | `apartamento` `casa` `terreno` `comercial` `rural` `garagem` `outro` |
| `address` `complement` `condo` `neighbourhood` `city` `cep` | Where it is |
| `area_private` `area_total` `area_land` | m² |
| `bedrooms` `suites` `bathrooms` `parking` | Counts. `bathrooms` includes those of the suites and is absent when the text doesn't settle it. Caixa's list writes only "WC", which is no count |
| `floor` | In the source's words: `3º andar`, `4º pavimento` or `térreo`. The 4th pavimento is often the 3rd andar, so one is never turned into the other |
| `built` | Year of construction: as stated, else the year of the occupancy permit (habite-se). `origin.built` is `predio` when it comes from other listings at the same street number that agree |
| `storeys` | Storeys of the building in the city of Rio's street-number survey (`docs/fields.md`) |
| `apparent_age` | Years, only when a valuation says so |
| `condo_fee` `iptu` | Reais a month and reais a year. Current charges only, never arrears; absent when the period is not stated |
| `share` | Percent of the property on sale, when below 100 |
| `appraisal` | Seller's or court's valuation |
| `rounds` | `[{n, date, start, min}]`, in date order. In a `venda_direta` with two rounds they are its two phases: `n` in phase order, `date` the end of the phase, and `start`, present only when a source states an opening date and hour, when it opens. `rounds`, `price`, `price_round`, `appraisal` and `modality` are one source's, never pieced together: the one, among the most authoritative, whose next round is soonest. It is `sources[0]`, and `case_number` is its own when it states one. Where other ads of that sale ask another minimum for a round, it is the seller's own figure, else one stated for the lot over one computed from a general rule, else the higher, always flagged `preco_divergente`. `appraisal` and `modality` it lacks come from the other ads of the same sale when they agree. Sources that differ on a date are flagged `data_divergente` |
| `price` | Lowest minimum among rounds that are not over yet, or the direct-sale price. `price_round` says which round. In a `venda_direta` with two phases it is the minimum of the first phase still open or the next to open, not the lowest. Where ads disagree about the phase in course, an ad that states when the phases open and end decides when the first ends, and with none the higher price stands until the latest day any gives for it; the later price is never below the platform's floor. A sale is not closed while a source still lists it as open |
| `price_suggested` | Optional. The suggested value, when the site states it takes offers from `price`, below it. Only beside `sujeito_aprovacao`, and never below `price`. Another site quoting this value is no `preco_divergente` |
| `sale` | `leilao` `licitacao_aberta` `venda_online` `venda_direta` |
| `modality` | `judicial` `extrajudicial` |
| `seller` `auctioneer` | Companies only |
| `occupancy` | `livre` `ocupado`; absent when unknown |
| `debts` | `{iptu, condo}`, each `comprador`, `vendedor` or `parcial`; plus `iptu_amount`, `condo_amount` |
| `commission` | Auctioneer's commission, percent |
| `financing` `fgts` | `true` or `false`; absent when not stated |
| `matricula` `cartorio` `case_number` | Registry and court references. `cartorio` keeps the source's spelling |
| `registry_office` | `{office, city}`, `cartorio` normalised: `9º Ofício de Registro de Imóveis`, `2º Ofício de Justiça` (towns where it registers property) or `1ª Circunscrição de Registro de Imóveis`. Only when the ordinal and the town are certain: the ordinal must be an office of that town (the list in `matricula.md`), or 1 to 3 where there is no list. A `cartorio` that names no town takes the listing's only in the capital (offices 1º to 12º) |
| `photos` | Up to 6 links, Caixa's last. The page writes the source on each one (`src/lib/leiloes/photos.ts`) |
| `photos_illustrative` | Those of `photos` whose site says they are only illustrative |
| `photo_sources` | `{link: stage}` for photos that are not from the listing's own ads: `outro_site` `predio` `rua` (taken from the street, the camera facing the door) `rua_proxima` (the nearest photo on the same street, up to about 50 m away: it may not show the building). The street photo comes last in `photos`. See `photos.md` |
| `photo_authors` | `{link: name}` of who took a street photo (Mapillary), for the credit |
| `photo_dates` | `{link: "YYYY-MM"}`, when a street photo was taken. The page shows it, and ignores any other format |
| `photo` | Where the first picture shown comes from: `anuncio` `ilustrativa` `outro_site` `predio` `rua` `rua_proxima` `aerea` (drawn by the page from `geo`) or `nenhuma` |
| `geo` | `{lat, lon, precision, source}`. `precision`: `numero` (that door), `proximo` (a door close by), `rua` (the middle of a short street), `bairro` (the middle of the neighbourhood: never use it for a picture). `source`: `cnefe` `rio` `nominatim` |
| `edital_url` `registry_url` | Documents. `registry_url` is a copy of the matrícula: a file of its own, or the edital at the page where the copy starts (`…#page=7`) |
| `registry_issued` | The day that copy was issued, when it could be read. `origin` says from which file |
| `registry_acts` | Burdens the edital cites: `[{act: "R-5", kind: "hipoteca"}]`. Not whether they still stand |
| `furnished` `luxury` | `true` only when the text says so |
| `kept` | `{edital, matricula: date}`. Present when values come from a document that could not be read in this run: the day it was last read. Dropped after 30 days, and at once when the document is gone or disallowed. Debts read under older extraction rules (`rules` in cobertura.json) are not kept |
| `flags` | Red flags: `fracao` `uso_e_posse` `direitos` `acao_judicial` `area_divergente` `preco_divergente` `data_divergente` `recurso_pendente` (the documents say appeals are pending; `acao_judicial` stays beside it unless the text shows it is the same case) `inalienabilidade` (a clause on the matrícula with no cancellation) `indisponibilidade` (a freeze the text states is registered on the matrícula and left to the buyer to lift; a list of alternatives like "gravame/penhora/indisponibilidade" states none) `posse_disputada` (somebody claims possession; `occupancy` is then absent unless the property is said to be occupied) `avaliacao_atualizada` (the appraisal, and the minimum with it, is updated up to the auction) `penhora_parcial` (the seizure on the matrícula covers only a part of the property: check what is being sold; `fracao` is only for a share on sale) `sujeito_aprovacao` (information only, it does not lower the maximum bid: the site says the seller may refuse the offer) `outro_leilao` (the same matrícula was sent to auction in another case, result unknown; that sale's prices and dates are not sent) |
| `market` | `{ppm2, n, level, source, ref, basis, url, area, units, err, err80, ppm2_hood, x_street, x_building, hood}`, always for the listing's own property type. `ppm2` R$/m². `level` what it rests on: `predio` (sales in the listing's own building), `rua` (its street), `bairro` or `cidade` (outside Rio only); the first two exist only in the city of Rio, from registered sales. `n` comparables at that level, absent when the source does not publish it. `ref` reference month `YYYY-MM`. `basis` `asking` (advertised prices) or `transaction` (prices paid, no asking discount applied). `url` source page. `area` the typical size in the reference sample. `units` lots on sale at the same street number. `err` and `err80`: half of the figures like this one missed the price paid by at most `err`%, and 4 in 5 by at most `err80`%, for `transaction` figures measured on sales they had not seen, for `asking` ones only against bank appraisals; the page's confidence comes from them. Where the model of Rio's registered sales is used: `ppm2_hood` the neighbourhood's price at this size, `x_street` and `x_building` what the street and the building multiply it by (absent below 0.5%), and `hood` the neighbourhood priced, when the city's register puts the address in another one than the ad. See `market-value.md` and `market.md` |
| `sources` | `[{name, url, price_1, price_2, date_1, date_2}]`, one per place it was found |
| `origin` | `{field: provenance}`, only for values that are not from `anuncio` |
| `first_seen` | Date it first appeared here |
| `ended` | Only in `leiloes-passados.json`: the day it finished or left the sources |

## `mudancas.json`

What changed since earlier runs, for the page's recap. Optional: without it the page says there is no comparison yet.

`{since, reading, changes: [{id, date, kind, from, to}]}`. `since` is the day comparisons started; changes dated that day
are corrections of ours and are not shown. `reading` is the version of how we read prices and dates. `id` is an open listing in
`leiloes.json`, `date` the day of the run that noticed the change, São Paulo time. At most one change a listing and run,
kept for 8 days.

| `kind` | Meaning |
|---|---|
| `preco` | The minimum of the same round fell by 1% or more, told by the same sites, which agree on it. Only this one has `from` and `to`, in reais |
| `segunda` | Its first date passed, and a later one that was already known is next |
| `rodada` | It got a date later than every one it had, the last of which is over or gone. Not when its sites disagree on the dates |

New listings are not here: `first_seen` says it. A dearer price is not a change. **A correction of ours can look like a fall:** a PR that
changes how prices or dates are read raises `READING` in `screener/history.py`, and the first run after it compares nothing.
