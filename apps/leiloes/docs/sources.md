# Sources

Researched 22 and 23 Dec 2026. Every source is read without login, at one request per 3 s per host,
with robots.txt respected. Sites that refuse automated access are skipped, never worked around.

## In use

One module per platform, in `screener/scrapers/`. Each exposes `SOURCES`.

| Module (platform) | Sites | How |
|---|---|---|
| `suporte` (Suporte Leilões) | Portella, De Paula, Rymer, Fabiano Ayupp, Rodrigo Costa, Leilões JÁ, Sevidanes, Edgar Carvalho | Lot pages embed the record as JSON |
| `suporte_eventos` (Suporte Leilões, `/buscador`) | Leilão Brasil, Façanha, Alexandro*, Ricart* | State search plus lot pages with embedded JSON |
| `suporte_next` (Suporte Leilões, newer front end) | Gustavo Lourenço | The auction list embeds one record per card |
| `degrau` (Degrau Publicidade) | Franco, PW, Silva, Destak, Portal Bayit, Teles, Erika Maciel | Sitemap, lot pages and the public `POST /ApiEngine/GetRealTime` the pages call for dates and bids |
| `leilaopro` (LeilãoPro) | Rafael Coutinho, NS Leilões | Search and lot pages |
| `msis` | Silas and Anderson (one shared catalogue), Alexandre Costa | Public list paged by form POST |
| `leiloesjudiciais` (Leilões Judiciais) | Rio Leilões, HD Leilões, Fábio*, Gilson* | Public JSON list from a form POST |
| `grupolance` | Grupo Lance (lancejudicial is the same site) | State page and lot pages |
| `biasi_frazao` | Biasi, Frazão | Search or sitemap plus lot pages; bank sales |
| `lance_fidalgo` | Lance no Leilão, Fidalgo | Auction and lot pages |
| `paulobotelho`, `schulmann`, `mvleiloes`, `mondaini`, `nakakogue` | One site each | Server-rendered pages. Nakakogue's RJ lots are mostly Caixa's |
| `mega` | [Mega Leilões](https://www.megaleiloes.com.br) | State search plus lot pages |
| `zuk` | [Portal Zuk](https://www.portalzuk.com.br) | Apartment and house pages for the state |
| `sindicato` | [Sindicato dos Leiloeiros RJ](https://sindicatodosleiloeirosrj.com.br/editais/) | Full notices from the last 100 days; free text, one listing per property |
| `leilaovip`* | LeilãoVip (HastaVip redirects there) | The site's own search form for RJ, plus lot pages. Its file host refused us (HTTP 403), so editais there may stay unread |
| `sold` | Sold (Superbid group) | The offer search its own pages request, no login or key |
| `leiloeiro_publico` | Leiloeiro Público | The category page's own JSON, then the RJ lot pages. Mostly federal (PGFN) direct sales |
| `d1lance`* | D1Lance | The property map page, plus lot pages with embedded JSON |
| `caixa` | [Caixa official list](https://venda-imoveis.caixa.gov.br/listaweb/Lista_imoveis_RJ.csv) | CSV downloaded by hand: the site answers scripts with a CAPTCHA |

\* The site's robots.txt shuts out named AI crawlers but not this scraper. Added on the owner's decision of 23 Dec 2026.

## Skipped

| Source | Reason |
|---|---|
| Cravo, Machado, Daniel Garcia, JV | HTTP 403 |
| Maurício Mariz | Readable, but nothing listed |
| Saraiva, GP | Readable, but nothing in RJ on 23 Dec |
| Sublime | Its nine RJ lots are all on Sold, with better dates and areas |
| Brame | Its data needs an API key |
| BSP | Empty JavaScript page; not looked into further |
| Lopes, Mauro Marcello | Site did not answer |
| Leilão Imóvel, Sodré Santoro, Leje, Jonas Leiloeiro, Fernando Leiloeiro, Leiloeiro Nacif, WMS | HTTP 403 (bot challenge or refusal) |
| Superbid, Milan, João Emílio | robots.txt disallows, or is itself refused |
| Sindicato JSON API | Asks for authentication (401). The public search page is used instead |

## Checked, nothing to read

| Source | State |
|---|---|
| Rogério Menezes, Murilo Chaves, Alfa Leilões | No open property lot in RJ. No scraper, so check again now and then |
| Maurício Kronemberg | Home page redirects to a page that returns 404 |
| Roberto Haddad, Marcella Cals, Antonio Ferreira, Raul Barbosa, Valdir Teixeira | Art and antiques |
| Spencer, Simon | No RJ lot seen (Simon's list needs JavaScript, so this is unconfirmed) |
| Lut | Redirects to Portal Zuk |
| Ana Lúcia, Andrea, Rodrigo Portella, Silvani, Leilões RJ, Publicum, Sérgio Represas, Tostes, Aline Freire, Fernando Braga, Gabriel, Marcos Costa, Pedro Almeida | Site did not answer |

## Not yet covered

Portal de Leilões Judiciais, PublicJud, Kwara (only through Zuk partner
cards), Pestana, Freitas, HastaPública, Rafael-style LeilãoPro sites not yet found, and the JUCERJA register
itself, which was not retrieved. Some sites listed on the Sindicato post there and are covered that way only.

## Limits

- Portal Zuk shows 30 results per page and loads the rest through a call its robots.txt
  disallows. The run warns if the apartment or house page is ever cut off.
- Portal Zuk edital pages are disallowed to robots, so they are never fetched.
- Several auctioneer sites do not state bedrooms or occupancy; those fields stay empty.
- `msis`: only the first page of lots inside one auction is read. Undated lots ("A MARCAR") are left out.
- Court notices name parties and neighbours. Descriptions are never exported.

## Bancos e vendas diretas

Checked 23 Dec 2026 with the project's own client (robots.txt respected, no login).

### Works

| Source | How | Notes |
|---|---|---|
| Caixa | Official RJ CSV, asked for once per run; the committed copy is used if it is refused | The site served the list on 23 Dec (dated 22 Dec). Detail pages are not read: no dates, occupancy, matrícula or edital. |
| [Seu Imóvel BB](https://seuimovelbb.com.br) | The catalogue's own list request (no login), then each property page | Sales are run by a partner auctioneer. No edital link on the portal; few areas are stated. |
| [Emgea](https://www.emgea.gov.br/imoveis) | One server-rendered list | **Sales suspended** (notice on the property pages), so nothing is listed. The scraper reports this and resumes by itself when the notice goes. |

### Carried by auctioneers (no usable portal of their own)

The auctioneers named come from news and search results, not from the bank's page; confirm in their listings.

| Seller | What was found | Where to look |
|---|---|---|
| Itaú | Its property page says the new site is coming soon; auctions are held on the auctioneers' sites | Portal Zuk and others |
| Bradesco | See `vitrinebradesco.com.br` below | Portal Zuk and others |
| Santander | `santanderimoveis.com.br` refuses robots.txt | Portal Zuk, Superbid / Sold |
| Banco Inter | No property page found on inter.co | Sold, Frazão |
| Daycoval | The page is an empty JavaScript shell, no listing read | Portal Zuk |

### Skipped

| Source | Reason |
|---|---|
| [Resale](https://www.resale.com.br) / Pagimovel | The list comes from an API that requires an `X-API-KEY` header. Not used. **JP to decide** (or ask Resale for access); it sells stock of several banks. |
| Vitrine Bradesco | The site is a shell; robots.txt of `api.vitrinebradesco.com.br` disallows. |
| Santander Imóveis | robots.txt answers 403. |
| BRB | HTTP 403. |
| Rioprevidência | robots.txt disallows everything. |
| [Imóveis da União (SPU)](https://imoveis.vendasgov.serpro.gov.br) | Public JSON works, but none of the 98 RJ records is on offer (77 in process, 11 sold, 10 authorised). Worth adding a scraper when one opens. |
| Banco Pan, Safra, Banrisul, Sicoob, Sicredi, BMG | No property-sale page found at the addresses tried (and, for Safra, in its sitemap). |
| Previ, Funcef, Petros, Correios, INSS, BNDES | No listing in the page served. |
| Poupex, Creditas | Partner developments or no sale page; not bank-owned stock. |
| Reviver Patrimônio (Prefeitura do Rio) | A few municipal edital PDFs, not a structured list. |
| Receita Federal | Not checked. |
