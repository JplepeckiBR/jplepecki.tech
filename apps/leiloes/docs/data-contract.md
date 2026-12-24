# Data contract

The single agreement between scrapers, pipeline, return estimate and page.

## Flow

1. A scraper returns `list[Listing]` (`screener/models.py`): one per lot on one source, open or recently closed.
2. `documents` reads linked PDFs and fills fields that are still empty.
3. `dedupe` merges listings of the same property into one record.
4. `market` attaches a reference price per m².
5. `export` writes `leiloes.json` (open), `leiloes-passados.json` (finished) and `cobertura.json` (metrics per run).
6. The page computes the return in the browser (`src/lib/leiloes/estimate.ts`), because every assumption is a setting.

## Rules

- **Unknown stays unknown.** Leave the field out. Never fill in a guess, and never use 0 for "not stated".
- **Provenance.** `Listing.origin[field]` is `anuncio`, `edital`, `matricula` or `calculado`.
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
| `bedrooms` `suites` `parking` | Counts |
| `share` | Percent of the property on sale, when below 100 |
| `appraisal` | Seller's or court's valuation |
| `rounds` | `[{n, date, min}]`, in date order. `rounds`, `price`, `price_round`, `appraisal` and `modality` are one source's, never pieced together: the one, among the most authoritative, whose next round is soonest. It is `sources[0]`, and `case_number` is its own when it states one. Where other ads of that sale ask another minimum for a round, it is the seller's own figure, else one stated for the lot over one computed from a general rule, else the higher, always flagged `preco_divergente`. `appraisal` and `modality` it lacks come from the other ads of the same sale when they agree. Sources that differ on a date are flagged `data_divergente` |
| `price` | Lowest minimum among rounds that are not over yet, or the direct-sale price. `price_round` says which round |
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
| `edital_url` `registry_url` | Documents |
| `furnished` `luxury` | `true` only when the text says so |
| `kept` | `{edital, matricula: date}`. Present when values come from a document that could not be read in this run: the day it was last read. Dropped after 30 days, and at once when the document is gone or disallowed. Debts read under older extraction rules (`rules` in cobertura.json) are not kept |
| `flags` | Red flags: `fracao` `uso_e_posse` `direitos` `acao_judicial` `area_divergente` `preco_divergente` `data_divergente` `recurso_pendente` (the documents say appeals are pending; `acao_judicial` stays beside it unless the text shows it is the same case) `inalienabilidade` (a clause on the matrícula with no cancellation) `posse_disputada` (somebody claims possession; `occupancy` is then absent unless the property is said to be occupied) `avaliacao_atualizada` (the appraisal, and the minimum with it, is updated on the auction day) `penhora_parcial` (the seizure on the matrícula covers only a part of the property: check what is being sold; `fracao` is only for a share on sale) `outro_leilao` (the same matrícula was sent to auction in another case, result unknown; that sale's prices and dates are not sent) |
| `market` | `{ppm2, n, level, source, ref, basis, url}`. `ppm2` R$/m²; `level` `predio` (the listing's own building, flats only), `rua` (the listing's street, at its size band when that has enough sales), `faixa` (neighbourhood and size band), `bairro`, `cidade` or `regiao`; `rua` and `faixa` exist only in the city of Rio, from registered sales (`predio` and `rua` for flats only, `faixa` for flats and houses); `ppm2_hood` the neighbourhood's median when one of these replaced it; `dominated` true when one building has more than half of the sales of the group; `p25`/`p75` quartiles of R$/m² of the same sample, where the source gives them; `n` number of comparables, absent when the source does not publish it; `ref` reference month `YYYY-MM`; `area` the typical size in the reference sample, `units` the number of lots on sale at the same street number; `basis` `asking` (advertised prices) or `transaction` (prices paid, no asking discount applied); `url` source page; always for the listing's own property type. See `market.md` |
| `sources` | `[{name, url, price_1, price_2, date_1, date_2}]`, one per place it was found |
| `origin` | `{field: provenance}`, only for values that are not from `anuncio` |
| `first_seen` | Date it first appeared here |
| `ended` | Only in `leiloes-passados.json`: the day it finished or left the sources |
