# Property facts (brief, item 19)

Bedrooms, suites, bathrooms, parking, floor, condo fee, IPTU, year built and apparent age: where they come from, how
often they are known and what was tried. Code: `screener/facts.py`, `fields.py`, `buildings.py`. Tests: `test_facts*.py`,
`test_buildings.py`.

**Status (24 December 2026):** the code is finished and tested. Live figures below the table are filled in after the
first refresh that runs it.

## Coverage

Open homes (flats and houses) in the data of 24 December, 11:59 UTC: 5,157, of which 4,599 are only on Caixa's own list.
"After" is an offline replay of the same day's cached pages, notices and certificates.

| Fact | Before, all homes | After, all homes | Before, homes not only on Caixa's list (558) | After |
|---|---|---|---|---|
| Bedrooms | 4,447 | 4,447 | 322 | 322 |
| Parking | 2,173 | 2,173 | 200 | 200 |
| Suites | 11 | 13 | 11 | 13 |
| Bathrooms | 0 | 193 | 0 | 193 |
| Year built | 0 | 473 | 0 | 113 |
| Storeys of the building | 0 | 230 | 0 | 58 |
| Floor | 0 | 15 | 0 | 15 |
| IPTU a year | 0 | 4 | 0 | 4 |
| Condo fee a month | 0 | 3 | 0 | 3 |
| Apparent age | 0 | 1 | 0 | 1 |

Bathrooms, condo fee and IPTU stay rare because the sources don't state them, not because the text goes unread:

- **Caixa** (89% of homes) gives bedrooms and parking in its list, and for the rest only "WC". Of 111 of those homes that
  PW Leilões also describes, 8 have two or three bathrooms, so "WC" is not taken as one.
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
   "do prédio". Used only when every flat that states a year agrees. Of 63 addresses with a stated year, 7 had two or
   more independent readings and all 7 agreed.

The year is the stated one, or else the year of the occupancy permit (habite-se). A text that contradicts itself gives
nothing. No model reads anything: the rules reach what is there, and a small model would add guesses.

## The city's open data

- **Used: storeys of the building**, from "Número de porta" (Instituto Pereira Passos, data.rio, CC BY 4.0): 45,536
  numbers with buildings in `data/predios.json`, rebuilt by hand with `python -m screener.buildings_build`. The survey
  rests on photographs of 2013 and later visits, so it is left out when the flat's number is higher than the building
  or the building was finished in 2013 or later. Shown as "Andares do prédio".
- **Not available:** no open dataset found gives the year of construction, the number of units or the IPTU of one
  building in Rio. The ITBI sales file has type and size but no year and no bedrooms. IPTU is open by street only.
- **Left alone:** the city's certificate pages (CAPTCHA) and one development dataset marked confidential.

## Market value: no change

Added to the model only if the back-test showed a lower error. None did.

| Tried | Data | Median error before | After |
|---|---|---|---|
| Storeys, building not seen before | 5,195 ITBI sales | 17.4% | 16.6%, but 80% of errors within 33.3% became 33.6%, and a constant alone gives 17.1% |
| Storeys, building seen before | 2,401 ITBI sales | 12.1% | 11.9%; a constant alone gives 11.7% |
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

## Decisions

- "4º pavimento" is not turned into "4º andar": the 4th pavimento is often the 3rd andar.
- An IPTU amount with no period ("Custos mensais IPTU: R$ 446,33" beside "IPTU 2026" on other pages of the same site) is
  left out.
- The card shows only bedrooms, bathrooms and parking, as icons. Everything else is on the property screen. What is not
  known is not mentioned.
- Notices on hosts that refused us (rafaelcoutinho.lel.br, cdn1.megaleiloes.com.br, s.superbid.net,
  documentacaoleilao.portalzuk.com.br) were not fetched for this measurement.
