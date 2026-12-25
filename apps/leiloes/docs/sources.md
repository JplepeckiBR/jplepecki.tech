# Sources

## Status of item 23 (24 Dec 2026)

| Part | State |
|---|---|
| Matrícula, free copy first | merged (PR 71). See `matricula.md` |
| Source inventory | done: `sources-register.md` (JUCERJA, name by name) and the tables below |
| Coverage against two aggregators | measured, below |
| New readable sources | 16 auctioneers added |
| "Fontes não lidas" on the page | in Ajustes, 42 links (`src/lib/leiloes/unread.ts`) |
| Coverage after, on live data | measured on the refresh of 25 Dec 2026, below |

## Inventory

| Group | Checked | Read | Added now | Refuses us | Other |
|---|---|---|---|---|---|
| Auctioneers in the JUCERJA register, not cancelled | 187 | 30 | 16 | 24 | 15 have nothing in RJ, 11 answer but cannot be counted, 13 did not answer, 45 without a site found, 33 art or no property |
| Courts | TJRJ, TRF2, JFRJ, TRT1 | none | none | TRT1 | The others publish notices or the auctioneers' register, not a list of lots. Their sales reach us through the auctioneers |
| Banks and servicers | 20 | Caixa, BB, Emgea | none | Santander, Vitrine Bradesco, BRB, Rioprevidência, Resale, Pagimovel | The rest have no list of their own |
| Federal sales | 5 | PGFN lots through Leiloeiro Público | none | Comprei | SPU has none on offer; INSS and Correios show no list; Receita Federal not confirmed |
| National platforms | 20 | Mega, Zuk, Sold, Biasi, Frazão, Grupo Lance and others | none | Superbid, Sodré Santoro, Milan, Pestana | Kwara, HastaPública, Bom Valor and PublicJud answer, but no count for RJ could be read |

## Coverage before and after

Open listings on 24 Dec 2026. Ours: data of 15:08 UTC, one listing per property. The aggregators count adverts their own
way and may repeat a property, so the share is a guide, not an exact figure.

| | Ours | [Nexus](https://nexusleiloes.com.br/leilao-de-imoveis/rj) | [Spy Leilões](https://www.spyleiloes.com.br/imoveis-leilao/rj) |
|---|---|---|---|
| **RJ state** | **5,646** | 6,189 (we have 91%) | 6,562 (86%) |
| Flats | 3,923 | 4,226 | 4,286 |
| Houses | 1,232 | 1,325 | 1,395 |
| Commercial (Nexus: with buildings and warehouses) | 288 | 411 | 530 |
| Land | 156 | 186 | 261 |
| Rural | 12 | 25 | 46 |
| **Rio city** | **2,822** | 3,180 (89%) | 3,347 (84%) |
| Flats, Rio city | 2,458 | 2,698 | 2,690 |
| Commercial, Rio city | 206 | 312 | 400 |
| **Without Caixa's own list**, state | 916 listings, 299 of them also on Caixa's list | 1,081 | not stated |
| Court sales, state | 333 | 345 | 514 |

- **Where the gap is:** commercial property, land and rural, and auctioneers' lots more than Caixa's (5,029 against Nexus' 5,108).
  27 auctioneers and 4 platforms that refuse us explain part of it; how much cannot be known without reading them.
- **After:** the 16 added sites had 22 open lots on 24 Dec. Six are adverts of one piece of land we already had
  (Campo Grande, matrícula 47,112). By address about 15 of the other 16 look new: 0.3% of the total, 1.6% of the auctioneers' part.
- **Measured on 25 Dec (17:32 UTC):** 5,693 open listings, 963 of them from auctioneers and banks other than Caixa's own list (916 before). All 16 added sites
  answered GitHub. They are in 18 listings, 16 of which nobody else has. Against the aggregators' counts of 24 Dec, not taken again: 92% of Nexus, 87% of Spy.
- **Against each auctioneer's own list:** the last full run (13:34 UTC) paged through the lists of the 38 answering sites and
  logs "lots read, in RJ" for each (known limits of two platforms are under Limits). Lots left out are other states, closed ones or sales without a date.
- **By city:** the aggregators' pages were read for the state and Rio city only. Reading stopped when we found that both terms of use forbid
  automatic reading, though robots.txt allows it. No scraper was built and none should be without permission.

## Who could be asked

| Who | What to ask | Why |
|---|---|---|
| **PW, Destak, Silva, Teles, Erika Maciel, Portal Bayit** | To let our reader in from GitHub's servers | One platform (Degrau), so one request to it may open six sites. The scrapers exist |
| **MV, NS, Fidalgo** | The same | Scrapers exist |
| Resale / Pagimovel | An API key | Stock of several banks behind one list |
| Superbid | Partner access | Its material mentions integration APIs. Several RJ auctioneers use its white label |
| Brame | An API key | Its data already comes from an API |
| Nexus, Spy Leilões, Leilão Imóvel | A feed or permission | They already gather the state |

Nobody was contacted.

Researched 22 and 23 Dec 2026. Every source is read without login, at one request per 3 s per host,
with robots.txt respected. Sites that refuse automated access are skipped, never worked around.

## In use

One module per platform, in `screener/scrapers/`. Each exposes `SOURCES`.

| Module (platform) | Sites | How |
|---|---|---|
| `suporte` (Suporte Leilões) | Camila, Portella, De Paula, Rymer, Fabiano Ayupp, Rodrigo Costa, Leilões JÁ, Sevidanes, Edgar Carvalho | Lot pages embed the record as JSON |
| `suporte_eventos` (Suporte Leilões, `/buscador`) | Leilão Brasil, Façanha, Alexandro*, Ricart* | State search plus lot pages with embedded JSON |
| `suporte_next` (Suporte Leilões, newer front end) | Gustavo Lourenço | The auction list embeds one record per card |
| `degrau` (Degrau Publicidade) | Franco, PW, Silva, Destak, Portal Bayit, Teles, Erika Maciel | Sitemap, lot pages and the public `POST /ApiEngine/GetRealTime` the pages call for dates and bids |
| `leilaopro` (LeilãoPro) | Rafael Coutinho, NS Leilões | Search and lot pages |
| `msis` | Silas and Anderson (one shared catalogue), Alexandre Costa, BSP*, Ricardo Corrêa*, Frederico*, Pedro Castro*, Brites, Ana Lúcia, Tostes*, Marcos Costa*, Octavio Vianna*, Onildo Bastos*, Silvani | Public list paged by form POST |
| `leiloesjudiciais` (Leilões Judiciais) | Rio Leilões, HD Leilões, Fábio*, Gilson*, Carlo Ferrari*, Deonízia*, Giordano, Rigolon | Public JSON list from a form POST |
| `grupolance` | Grupo Lance (lancejudicial is the same site; Miranda Carvalho shows the same catalogue) | State page and lot pages |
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
| Lopes | Site did not answer |
| Mauro Marcello, Elizabeth Amorim | Show a challenge page to programs |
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
| Andrea, Rodrigo Portella (.lel.br), Leilões RJ, Publicum, Aline Freire, Gabriel, Pedro Almeida | Site did not answer |
| Sérgio Represas, Fernando Braga, Davi Mattos, JJ, Vianna, Le Gentil, Karla Pepe, Leffa, Vinco | Readable on 24 Dec, no open property lot in RJ |
| Tassiana Menezes | Two lots of land on a Wix page. No reader: too little for one site |
| Alan, Hoppe, A. Costa, Fernanda Freire, Kron, Josimar, Leite, Carioca, Palácio, Walter Rezende | Answer, but their lots load by script, mostly from Superbid, which refuses |

## Not yet covered

PublicJud, Kwara (only through Zuk partner cards), HastaPública, Bom Valor and the national Leilões Judiciais portal. Some sites listed on the Sindicato post there and are covered that way only.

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
