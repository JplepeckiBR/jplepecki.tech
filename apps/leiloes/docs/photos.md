# Photos: two pictures per property

Items 18, 21 and 24 of the brief. Started 24 Dec 2026.

**Next step if this stops:** see the first row that is not done.

| Step | State |
|---|---|
| Page: a label on every photo, aerial view, map pin, "Ver no Street View" | done: PR 41, merged 24 Dec 2026 |
| Coordinates, photo checks, photos from other ads | done: PR 45, merged 24 Dec 2026 |
| Street photos (Mapillary) | done: `street.py`; the token is set since 24 Dec 2026 |
| Profile listings, and photos that do not vanish (item 21) | done: PR 61, merged 24 Dec 2026 |
| Two pictures (item 24): street photo beside the ad's, more addresses placed | done: PR 73 |
| Two pictures (item 24): card and property screen | done: PR 72 |
| Two pictures (item 24): coverage measured after the next refresh | done: 67.8% of the listings, 7 of 8 in the profile (25 Dec 2026) |
| Photos inside editais and laudos | tested, no usable pictures (below); kept on branch `leiloes/photos-documents` |

## The stages

`photos.attach` runs them on every refresh. A property without a photo of its own stops at the first of 1 to 3b that works;
the street photo and the aerial view are added to every property with a position good enough. The record keeps the stage
(`photo`, `photo_sources`; see `data-contract.md`), and the picture says it on its label.

| Stage | Label | What it does |
|---|---|---|
| 1. The ad | anúncio, Caixa, ilustrativa | Opens the first photo of each ad. A link that is dead, tiny, a banner or a flat colour is dropped and the next one is tried. A file that appears under 3 buildings is a placeholder |
| 2. The edital or laudo | edital | Tested and left out: no usable pictures (below) |
| 3. Another ad | outro site | An open or finished ad of the same matrícula, or of the same address and unit |
| 3b. The building | prédio | For a flat: Caixa's street photo of another flat at the same street number. Not an auctioneer's photos, which may show that flat's rooms |
| 6. The street | rua | Mapillary, only with the secret `MAPILLARY_TOKEN`. The exact door, with a camera up to 40 m away that faces it |
| 6b. The street, nearby | rua (próximo) | The nearest Mapillary photo on the same street, up to 50 m from the position. It may not show the building |
| 5. From above | vista aérea | Drawn by the page from the coordinates: the city's 2025 orthophoto in Rio, Esri World Imagery elsewhere, credited under the picture |
| None | map pin | No address, or one that could not be placed |

A site that refuses a photo, or answers with a bot check, is left alone for that run and its links stay. A slow server or
a web page in the photo's place proves nothing, so the link stays too. Verdicts are kept for about 30 days (dead links: 3), as hashes; no picture is stored.

## At least two pictures (item 24)

Target: a street-level view and an aerial view for every listing, on top of the ad's photos.

Listings by number of pictures, the aerial view included. The profile is the default one of Hoje: R$ 4 to 15 million, 15 high-end
neighbourhoods, apartments, houses and land.

| Data | Open listings | 2 or more | 1 | None | Profile | Profile, 2 or more |
|---|---|---|---|---|---|---|
| Before: refresh of 24 Dec 2026, 15:08 UTC | 5,646 | 3,435 (60.8%) | 2,196 | 15 | 8 | 6 |
| Trial of this code on the same data, 24 Dec 2026, 22:42 UTC | 5,646 | 3,818 (67.6%) | 1,815 | 13 | 8 | 7 (87.5%) |
| First automatic refresh with this code, 25 Dec 2026, 17:32 UTC (run 51810720080) | 5,693 | 3,862 (67.8%) | 1,814 | 17 | 8 | 7 (87.5%) |

**The target of two for every listing is not met.** What limits it is the addresses, not the pictures.

- In both runs 108 listings reach two only with a picture the ad marks as illustrative.
- In the refresh the street photo reaches 1,100 listings (152 "rua", 948 "rua (próximo)"); in the trial 1,087, with 429 pictures, 32 MB. Nearly all of them already
  had the ad's photo and the aerial view, so it adds a third picture more often than a second one.
- **1,809 of the 1,814 listings left with one picture have no usable position**: the ad names only the neighbourhood, or a number that no
  register has. They show the ad's photo and, with an address, the map link. In the profile it is `b6811c509aa4`, Rua Redentor, whose ad and edital give no number.

**The street photo** (`street.py`):

- The camera must stand on the listing's own street: the nearest door to it in the IBGE register is on that street.
- "rua" needs the exact door in both registers, the IBGE's and the city's (so only in Rio), at most 150 m apart, a camera 4 to 40 m from both, turned to
  both by at most 28 degrees (45 for a wide lens), and a phone compass that agrees with Mapillary's own reckoning. A car parked in
  front, or a building set back behind trees, can still hide the property.
- Night pictures (outside 6 to 18 h, or too dark) and 360-degree ones are left out. The date is shown on the page.
- The nearest and straightest wins; age counts a little. Most of what Mapillary has here is from 2021 and 2024.
- The answer for each place is kept 90 days in the cache, the pictures too (960 px at most, about 80 KB each), and they are
  published on `leiloes-data` with their credits. Raise `RULES` in `street.py` when the choice changes.
- **Mapillary has nothing near about seven doors in ten.** It covers Rio's main streets well, and São Gonçalo, Nova Iguaçu and
  Campos hardly at all. For the rest there is the button "Ver no Street View".

## Coverage after each refresh

Add a row after each run that changes the stages. The numbers are in the run's log (`photos:` and `geocode:`) and in
`cobertura.json` (`photos`).

| Refresh | Open listings | 1. Ad's own photo | Ad's, marked illustrative | 2. Edital, laudo | 3. Another ad, building | 5. Aerial view | 6. Street | Map pin | Usable position |
|---|---|---|---|---|---|---|---|---|---|
| 24 Dec 2026, 11:59 UTC (run 51564535773) | 5,646 | 5,368 | 250 | left out | 0 | 16 | no token | 12 | 3,302 (58%) |
| 25 Dec 2026, 17:32 UTC (run 51810720080) | 5,693 | 5,410 | 250 | left out | 0 | 5 | 11 | 17 | 3,735 (65.6%) |

- In the run of 25 Dec: 2,448 positions at the exact number, 819 at a neighbour's door, 468 on the street, 1,545 only the
  neighbourhood, 413 none. Coordinates took 8 minutes and photos 8.5. No open listing lost its picture. Columns 1 to 6 count the first picture only.
- Positions in the run of 24 Dec: 2,327 at the exact number, 695 at a neighbour's door, 280 on the street, 1,931 only the
  neighbourhood (never drawn), 413 none.
- 535 of the 5,618 first photos were opened and are good pictures; no opened link was dead or a banner. The other 5,083
  are published unchecked: 4,951 are Caixa's and 132 are other sites'. 6 sites refused the check in this run, and each is
  left alone after its first refusal.
- Coordinates took 24 minutes, with an empty cache, and photo checks 5.
- **Target, every listing with an address has a picture: 11 listings are short of it.** They have an address or a road
  but no position good enough to draw: no number, a lot number only, or a number the registers do not have. They show the
  map pin. One more has no address at all.
- **All 16 aerial views were then checked by an independent reviewer** against the city's doors, map data and the ads: 13
  right, 2 wrong (Barra World, whose ad gives number 520 for a mall at 580; Estrada Benvindo de Novaes 2205, marked on the
  road) and 1 that could not be settled (Rua Santo Antônio 269, Campos: right street, number unproven; kept). One of the 13,
  Rua Presidente Nereu Ramos 265, rests on city records that disagree. That one and the 2 wrong ones joined the doubtful
  list, so from the next refresh they show the map pin: 13 aerial views and 15 pins on the same listings.

## The listings in the buyer's profile (item 21)

**All 9 have a picture, on the card and on the property screen.** On 24 Dec, 09:35 Rio, the three cards on Hoje were seen
with only a map pin. The data was right: the refresh of 11:59 UTC had a picture for each. The cause was on the page:

- While a picture was on its way, the card showed the same pin as a property that has no picture. The live page 0.3 s after
  opening looks exactly like the check of 09:35; 1 to 2 s later all three pictures are there. A slow connection stretches that.
- A photo of an ad had no time limit. If its site never answered, the pin stayed for good and the aerial view had no turn.
- We cannot tell which of the two happened at 09:35. Both are fixed.

Now a moving beige band says "loading", and the pin only says "no picture". When a photo has not arrived after 12 s on the
screen, the aerial view stands in for it; the photo goes on loading and takes its place when it arrives. With no exact
position there is no aerial view: the card tries the ad's next photo and keeps the band until one arrives or all fail. The
aerial view was already drawn on cards.

| Listing | Address | Picture | Why |
|---|---|---|---|
| `7beb76759e97` | Leblon, Av. Delfim Moreira 54 | aerial, exact number | The ad has no photo. It is offline (404), so the listing should leave at the next refresh |
| `3cb8777d1b85` | Barra, R. Ernani Vasconcelos 115 | ad, 6 photos | The house, with 115 on its wall. Never lost in the data |
| `b6811c509aa4` | Ipanema, Rua Redentor | ad, a promotional card | The ad's only picture: text over a wide aerial view. Neither the ad nor its edital gives the number, so there is no aerial view of the building |
| `31bc62ed59e5` | Copacabana, Av. Atlântica 2172 | aerial, exact number | The auctioneers' union notice has no photo |
| `0e653ccdca2c` | Barra, Av. Pepê 1208 | ad, 2 photos | The building's front |
| `2a48d368753f` | Barra, Av. Pepê 1050 | ad, 6 photos | The first is the kitchen area, the second the street |
| `712c35e93e52` | Ipanema, Prudente de Morais 1375 | Caixa | The building's front |
| `b7d0dd7c5052` | Leblon, Av. Delfim Moreira 54, 401 | ad, 6 photos | The building's front |
| `ef49bedfab6b` | Leblon, Timóteo da Costa 988 | ad, 6 photos | The plot from the street |

## A photo does not vanish without a reason

`guard.py`, before and after the photo stage. It asks nothing of any site, so it works even when that stage fails.

- An ad read without photos gets back the ones it had, and they go through the same checks as any other photo. Only when every
  ad the listing had is still one of its sources, and no other listing shows the photo: photos do not say which ad they came
  from, and a wrong photo is worse than none.
- `cobertura.json`, under `photos`: `restored` lists the listings that got photos back. An id that stays there run after run may
  be a photo the auctioneer took down on purpose. `lost` is `{id: reason}` for every open listing whose picture went away or
  fell back to the aerial view.
- Reasons: `link morto`, `imagem recusada` (too small, a banner, a flat colour or a placeholder), `filtro` (refused by its file
  name), `anúncio trocado` (one of its ads is no longer a source), `de outro imóvel` (another listing shows it), `emprestada`
  (another ad no longer lends it), `rua` (the street photo went away), `posição` (the aerial view went with the position),
  `leitura nova`.
- **When a scraper stops taking photos that were wrong, raise `READING` in `guard.py`.** Otherwise they come back. The number is
  kept for each source (`photos.reading`), so a source that was down that day is covered too.
- In the refreshes of 24 Dec (03:31, 06:59 and 11:59 UTC) no listing that stayed open lost its photos.

## Coordinates

`geocode.py`, in this order: the IBGE's address register of the 2022 census (CNEFE, downloaded once and kept as an
index), the city of Rio's map of door numbers, then Nominatim (1 request every 1.2 s, answers kept).

- The stated CEP or neighbourhood decides. If it has the street, an answer more than 300 m from its doors there is refused,
  whichever source gave it.
- With no CEP or neighbourhood, or one the register does not know, the name must be a single street in the town.
- "Rua B", "Rua 5" and "Rua Projetada 1" repeat even inside one neighbourhood: they need the CEP, or, except for
  "projetada", all their doors in that neighbourhood within a short walk.
- A missing number is placed at a neighbour's door only between two known doors less than 150 m apart (up to 100 numbers
  away), or up to 30 numbers from the last one. In Rio the city's own door, where it has it, replaces that guess.
- Neighbourhood borders cut streets: when the very number stands on the same street over the border, that door wins, or no
  position is given if it is too far.
- One address that ends up with two positions a walk apart uses neither.
- A neighbourhood-level position never gets an aerial view or a Street View button.
- (item 24) An ad often names the wrong neighbourhood of a long street. The number is then looked for along the whole street
  (`along`), and counts only where it stands among the close numbers: at least two within 300 m, and 80% of all of them.
- (item 24) In Rio, a name that is one street in the city's own register is that street, also when the ad's neighbourhood is
  another one up to 2.5 km away. The city's door is refused when the close numbers stand elsewhere. A new street with no doors yet is
  placed at the middle of its line, if no end is more than 250 m away ("rua").
- (item 24) "Rua A (antiga Rua B)", "atual", "PAA 12622", "APTO", "QUADRA" are cut from the street's name, and the other name is tried too.

**Item 24 raised the usable positions from 3,302 (58%) to 3,698 (65.5%) of the same 5,646 listings.** Check: for 119 addresses in Rio placed by
the new rule for long streets from the IBGE register alone, the city's own doors were 15 m away in the middle case and never
more than 150 m. An independent review
checked all 72 newly placed addresses, found 6 wrong (20 listings) and one doubtful, and the rules below were added; the 6 are now right or withheld.

- A street that has doors is not placed at its middle when none is near the number.
- Where the city's own close numbers disagree, or its door is more than 150 m from the IBGE's, a listing gets no position.
- A piece of a road from Nominatim is refused when the register's doors on it run more than 250 m away. This took positions from 19
  listings that had them.

What is still not placed, and why:

- No number on a long street ("S/N", common in Itaboraí, Itaguaí and Teresópolis), and names such as "Rua Projetada C".
- New condominiums whose number neither register has: Estrada de Santa Eugênia 2400 to 3000 (98 listings), Rua Guandu Mirim 1129,
  Estrada do Moinho 299, Rua Mauro Portugal. The city's nearest doors are hundreds of metres away, so any position would be a guess.
- Few of the 2,344 unplaced listings came with a CEP (148) or a condominium's name (5), so those two gave next to nothing. The
  editais add an address only when the ad has no number, which `documents.py` already did.
- The city's land parcels (GeoPAL) were tried for ads that give a PAL number. One of the first numbers checked, PAL 49488 for Avenida
  Marlene Cunha 400, is a plot 7 km away, so the ads' numbers cannot be trusted and this was left out.

An independent review of the first version found about 60 listings on the wrong street, nearly all with names of this kind.
These rules answer it, at a price: 58% of the open listings have a usable position, against 67% before.
The final review (24 Dec 2026, against the city's doors, neighbourhood borders and Nominatim) found no position among the
3,297 that its sources contradict, and left 7 listings
(4 addresses) in doubt. Those are in `data/posicoes-em-duvida.json` and get no pin or aerial view until someone settles the
doubt and removes the line. The check of the aerial views added 3 more addresses. "rua" positions are the least proven.

**First version, checked against the city's own map of doors** (random addresses in Rio, 24 Dec 2026):

| Precision | Compared | Typical error | Over 150 m |
|---|---|---|---|
| `numero` | 148 | 19 m | 2 |
| `proximo` | 49 | 21 m | 4 |

## Pictures inside editais and laudos: tested, no usable pictures

Measured on 24 Dec 2026, from a sample:

| | Editais | Laudos |
|---|---|---|
| Links tried | 71, from 16 sites | 19, all that 3 sites showed on the pages read |
| PDFs read (the rest: web pages, refusals, one error) | 34 | 16 |
| Images in them, repeats included | 198 | 242 |
| Too small (under 400 x 300) | 152 | 234 |
| Large enough but of the wrong shape, such as a side ornament | 34 | 0 |
| A letterhead repeated on several pages | 10 | 0 |
| A scanned page | 2 | 2 |
| Dropped for readable words | 0 | 1 |
| Passed | 0 | 5 |

- An independent reviewer looked at 44 of them: everything that passed and the largest of the rest. In the editais there
  was no photo among them: coats of arms, court stamps, ornaments, scanned text. In a laudo, the filter had wrongly dropped
  one real photo, a house front whose number counted as text.
- All six real photos were in one laudo. One showed only the surroundings.
- Every one of the laudos' listings already has photos in its ad. The 30 listings without a photo come from sites on whose
  sampled pages no laudo was found (LeilãoVip was not checked), so the stage would have published nothing.

These documents name people, so reading them for pictures is not worth it. The code, with an approval step for each picture,
is on the branch `leiloes/photos-documents`. It is worth another look if a site without photos starts to link laudos.

## Decisions

- The page draws the aerial view itself, so nothing is copied from the city or from Esri, and it also replaces a photo that
  stops loading between two refreshes.
- A photo from a merged ad is labelled "anúncio": every merged ad is an ad of this property and is listed as a source.
- Photos count as "ilustrativa" when their site says so, even when they load well.
- Rafael Coutinho's first picture is often a promotional card over a wide aerial view. It is the ad's own picture, so it
  stays, labelled "anúncio".
- LeilãoVip's file host refused us once, so its links are published unchecked.
- Coordinates and photo checks stop 4 hours into the run, whatever is left, so that the data is always
  published. Each works on a copy: one that hangs is left behind and changes nothing.
