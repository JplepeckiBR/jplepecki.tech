# Sources

Researched 22 Dec 2026. Every source is public, server-rendered and read without login.

## In use

| Source | Why | How |
|---|---|---|
| [Portella Leilões](https://www.portellaleiloes.com.br) | Rio auctioneer with judicial and bank sales in Barra | Lot pages embed the full record as JSON |
| [De Paula Leilões](https://www.depaulaonline.com.br) | Rio auctioneer, same platform as Portella | Same scraper |
| [Rymer Leilões](https://www.rymerleiloes.com.br) | Rio auctioneer, same platform | Same scraper |
| [Fabiano Ayupp](https://www.fabianoayuppleiloeiro.com.br) | Rio auctioneer with Barra lots, same platform | Same scraper |
| [Rodrigo Costa](https://rodrigocostaleiloeiro.com.br) | Rio auctioneer with Barra and Leblon lots, same platform | Same scraper |
| [Caixa official list](https://venda-imoveis.caixa.gov.br/listaweb/Lista_imoveis_RJ.csv) | Whole state, with city and neighbourhood | CSV downloaded by hand: the site answers scripts with a CAPTCHA. No auction dates or occupancy |
| [Leilões JÁ](https://www.leiloesja.com.br), [Sevidanes](https://www.sevidanesleiloeira.com.br), [Edgar Carvalho](https://www.edgarcarvalholeiloeiro.com.br) | Union members on the Portella platform | Same scraper |
| [Mega Leilões](https://www.megaleiloes.com.br) | National; had a Leblon beachfront apartment | State search plus lot pages |
| [Portal Zuk](https://www.portalzuk.com.br) | National; bank and partner lots | Apartment and house pages for the state |
| [Sindicato dos Leiloeiros RJ](https://sindicatodosleiloeirosrj.com.br/editais/) | Full notices from many Rio auctioneers that have no scraper here | All notices from the last 100 days; free text, so fields are best-effort |

## Skipped

| Source | Reason |
|---|---|
| Leilão Imóvel | Returns HTTP 403 with a bot challenge. Not worked around. |
| Alexandro Leiloeiro | robots.txt blocks AI crawlers, including Claude's, by name. This tool was built and first run by Claude, so it is left out. **JP to decide.** |
| Sindicato JSON API | Asks for authentication (401). The public search page is used instead. |
| Mário Ricart, Maurício Mariz, Machado, JV, GP, BSP, Daniel Garcia, Mauro Marcello | Site rules name AI crawlers, including Claude, or the site refused the request. **JP to decide** on the first kind. |

## Not yet covered (check by hand for recall)

Gustavo Lourenço, Paulo Botelho, Schulmann, Biasi, Sodré Santoro, Anderson Leiloeiro,
Mondaini Leilões (showed a Leblon lot in a web search), and any other auctioneer that does not post to the Sindicato.

## Limits

- Portal Zuk shows 30 results per page and loads the rest through a call its robots.txt
  disallows. The run warns if the apartment or house page is ever cut off.
- Portal Zuk edital pages are disallowed to robots, so they are never fetched.
