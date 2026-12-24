# Photos: one picture per property

Item 18 of the brief. Started 24 Dec 2026.

**Next step if this stops:** see the first row that is not done.

| Step | State |
|---|---|
| Page: a label on every photo, aerial view, map pin, "Ver no Street View" | done: PR 41, merged 24 Dec 2026 |
| Coordinates, photo checks, photos from other ads | done: PR 45, merged 24 Dec 2026 |
| Street photos (Mapillary) | done: `street.py`; waits for a token |
| Photos inside editais and laudos | tested, no usable pictures (below); kept on branch `leiloes/photos-documents` |

## The stages

`photos.attach` runs them on every refresh, and each property stops at the first that works. The record keeps the stage
(`photo`, `photo_sources`; see `data-contract.md`), and the picture says it on its label.

| Stage | Label | What it does |
|---|---|---|
| 1. The ad | anúncio, Caixa, ilustrativa | Opens the first photo of each ad. A link that is dead, tiny, a banner or a flat colour is dropped and the next one is tried. A file that appears under 3 buildings is a placeholder |
| 2. The edital or laudo | edital | Tested and left out: no usable pictures (below) |
| 3. Another ad | outro site | An open or finished ad of the same matrícula, or of the same address and unit |
| 3b. The building | prédio | For a flat: Caixa's street photo of another flat at the same street number. Not an auctioneer's photos, which may show that flat's rooms |
| 6. The street | rua | Mapillary, only with the secret `MAPILLARY_TOKEN`, only for the exact door and a camera that faces it |
| 5. From above | vista aérea | Drawn by the page from the coordinates: the city's 2025 orthophoto in Rio, Esri World Imagery elsewhere, credited under the picture |
| None | map pin | No address, or one that could not be placed |

A site that refuses a photo, or answers with a bot check, is left alone for that run and its links stay. A slow server or
a web page in the photo's place proves nothing, so the link stays too. Verdicts are kept for about 30 days (dead links: 3), as hashes; no picture is stored.

## Coverage after each refresh

Add a row after each run that changes the stages. The numbers are in the run's log (`photos:` and `geocode:`) and in
`cobertura.json` (`photos`).

| Refresh | Open listings | 1. Ad's own photo | Ad's, marked illustrative | 2. Edital, laudo | 3. Another ad, building | 5. Aerial view | 6. Street | Map pin | Usable position |
|---|---|---|---|---|---|---|---|---|---|
| 24 Dec 2026, 11:59 UTC (run 51564535773) | 5,646 | 5,368 | 250 | left out | 0 | 16 | no token | 12 | 3,302 (58%) |

- Positions in that run: 2,327 at the exact number, 695 at a neighbour's door, 280 on the street, 1,931 only the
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
