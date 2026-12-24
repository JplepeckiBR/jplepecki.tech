# Property facts (brief, item 19)

Bedrooms, suites, bathrooms, parking, floor, condo fee, IPTU, year built and apparent age: where they come from, how
often they are known and what was tried. Code: `screener/facts.py`, `fields.py`, `buildings.py`. Tests: `test_facts*.py`,
`test_buildings.py`.

**Status (24 December 2026):** live since the refresh published at 15:08 UTC. The live figures are below the table.

## Coverage

Open homes (flats and houses) in the data of 24 December, 11:59 UTC: 5,157, of which 4,599 are only on Caixa's own list.
"After" is an offline replay of the same day's cached pages, notices and certificates.

| Fact | Before, all homes | After, all homes | Before, homes not only on Caixa's list (558) | After |
|---|---|---|---|---|
| Bedrooms | 4,447 | 4,447 | 322 | 322 |
| Parking | 2,173 | 2,173 | 200 | 200 |
| Suites | 11 | 13 | 11 | 13 |
| Bathrooms | 0 | 193 | 0 | 193 |
| Year built | 0 | 472 | 0 | 113 |
| Storeys of the building | 0 | 212 | 0 | 52 |
| Floor | 0 | 15 | 0 | 15 |
| IPTU a year | 0 | 3 | 0 | 3 |
| Condo fee a month | 0 | 3 | 0 | 3 |
| Apparent age | 0 | 1 | 0 | 1 |

**Live, 15:08 UTC** (5,155 open flats and houses): bedrooms 4,447, parking 2,175, suites 13, bathrooms 81, year built 453,
storeys 212, floor 14, IPTU 16, condo fee 4, apparent age 1.

- **Bathrooms: 81, not 193.** PW Leilões and MV Leilões refused the scraper that day (HTTP 403 on robots.txt), so their
  listings were carried over from the refresh before, without the new fields. 111 of the 112 missing values are on homes
  first listed by Caixa that PW also describes. They come back when the sites answer; the block is not worked around.
- **IPTU: 16, not 3** (25 with commercial property and land). The replay had no full text for Portal Zuk and others, which state
  "IPTU anual". One page each from Zuk, LeilãoVip and D1Lance was opened and agrees; Sold's couldn't be confirmed that way.

Bathrooms, condo fee and IPTU stay rare because the sources don't state them, not because the text goes unread:

- **Caixa** (89% of homes) gives bedrooms and parking in its list, and for the rest only "WC". Of 111 of those homes that
  PW Leilões also describes, 8 have two or three bathrooms, so "WC" in the list is not taken as one.
- **Auctioneers that copy Caixa's detail page** (PW, Franco and others) do count: "2 quartos, WC, SL, COZINHA" for one and
  "2 WCS" for more. There a lone "WC" is read as one bathroom, and most of the 193 values (about 160) come from that.
- Notices usually give the unit's area and debts and nothing else; 324 of the 411 read cover several lots, and only the
  passage that names the property is used.
- Fees found in notices are nearly always arrears. Those are debts, not the monthly charge.

## Sources, in order

The first source that states a fact wins, and `origin` in the data says which one it was (absent means the ad).

1. The ad's own fields and its description.
2. The notice (`edital`), only the passage about the property.
3. The certificate (`matricula`): the year from any entry, floor and bathrooms only from the opening description.
4. The valuation report (`laudo`).
5. The building (`predio`): when papers of one flat give the year, the other flats at that street number get it, shown as
   "do prédio". Used only when every flat that states a year agrees. Where the city has several streets of the same name (1,577 names, and any "Rua B"), the neighbourhood must
   match too. Of 63 addresses with a stated year, 7 had two or
   more independent readings and all 7 agreed.

The year is the stated one, or else the year of the occupancy permit (habite-se). A text that contradicts itself gives
nothing. No model reads anything: the rules reach what is there, and a small model would add guesses.

## The city's open data

- **Used: storeys of the building**, from "Número de porta" (Instituto Pereira Passos, data.rio, CC BY 4.0): 40,730
  numbers with buildings in `data/predios.json`, rebuilt by hand with `python -m screener.buildings_build`. Street names that repeat in the city are left out. The survey
  rests on photographs of 2013 and later visits, so it is left out when the flat's number is higher than the building
  or the building was finished in 2013 or later. Shown as "Andares do prédio".
- **Not available:** no open dataset found gives the year of construction, the number of units or the IPTU of one
  building in Rio. The ITBI sales file has type and size but no year and no bedrooms. IPTU is open by street only.
- **Left alone:** the city's certificate pages (CAPTCHA) and one development dataset marked confidential.

## Market value: no change

Added to the model only if the back-test showed a lower error. None did.

| Tried | Data | Median error before | After |
|---|---|---|---|
| Storeys, building not seen before | 4,574 ITBI sales | 17.2% | 16.5%, but the limit that holds 80% of the errors rose from 32.7% to 33.0%, and a constant alone gives 17.0% |
| Storeys, building seen before | 2,118 ITBI sales | 12.0% | 11.8%; a constant alone gives 11.7% |
| Bedrooms, beside size | 474 Caixa appraisals, in two halves | 15.1% and 17.9% | 14.8% and 18.8%, the same as size alone |
| Age | 26 Caixa appraisals with a year | 14.3% and 25.9% | 14.9% and 24.8%: too few to tell |

Bedrooms and age can't be tested on real sales, because the sales file has neither. Appraisals are a weaker stand-in.
Size was already in the model.

## Hand check

30 homes from 16 sites, 12 of them in the neighbourhoods of the buyer's profile, were read by eye (by an AI reader that
had not seen the rules' answers) and compared:

- The rules agreed on 41 facts, missed 9 and gave 4 the reader did not have.
- Of those 4, 3 were right (they come from long certificates the reader had not been given) and 1 was wrong: a permit
  that belongs to another building named in the same certificate. That is fixed.
- 2 misses were fixed (both floors). The 7 that remain are left out on purpose or for lack of clarity, and are listed as
  `not_read` in `tests/fixtures/facts_hand_checked.json`.

The excerpts of all 30 now run as a test. The rules were adjusted after this comparison, so the test guards against
regressions and is not an error rate for new listings.

## Independent review

A second AI reader checked 125 values from ads and documents against their source text, drawn with its own random seed: none wrong, two doubtful.
One was fixed (an IPTU marked "isento" was shown as a cost). The other is a commercial building whose 4 spaces stay in the bank's use. The storeys
have no second source to check against, only the flat's own number.

## Decisions

- "4º pavimento" is not turned into "4º andar": the 4th pavimento is often the 3rd andar.
- An IPTU amount with no period ("Custos mensais IPTU: R$ 446,33" beside "IPTU 2026" on other pages of the same site) is
  left out.
- The card shows only bedrooms, bathrooms and parking, as icons. Everything else is on the property screen. What is not
  known is not mentioned.
- Notices on hosts that refused us (rafaelcoutinho.lel.br, cdn1.megaleiloes.com.br, s.superbid.net,
  documentacaoleilao.portalzuk.com.br) were not fetched for this measurement.
