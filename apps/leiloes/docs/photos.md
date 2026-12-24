# Photos: one picture per property

Item 18 of the brief. Started 24 Dec 2026.

**Next step if this stops:** see the first row that is not done.

| Step | State |
|---|---|
| Page: a label on every photo, aerial view, map pin, "Ver no Street View" | PR 41, branch `leiloes/photos-page` |
| Coordinates, photo checks, photos from other ads | branch `leiloes/photos-pipeline` |
| Photos inside editais; Mapillary | branch `leiloes/photos-documents` |

## The stages

`photos.attach` runs them on every refresh, and each property stops at the first that works. The record keeps the stage
(`photo`, `photo_sources`; see `data-contract.md`), and the picture says it on its label.

| Stage | Label | What it does |
|---|---|---|
| 1. The ad | anúncio, Caixa, ilustrativa | Opens the first photo of each ad. A link that is dead, tiny, a banner or a flat colour is dropped and the next one is tried. A file that appears under 3 buildings is a placeholder |
| 2. The edital | edital | Pictures inside the PDF. Published only after a person approves them (below) |
| 3. Another ad | outro site | An open or finished ad of the same matrícula, or of the same address and unit |
| 3b. The building | prédio | For a flat: Caixa's street photo of another flat at the same street number. Not an auctioneer's photos, which may show that flat's rooms |
| 6. The street | rua | Mapillary, only with the secret `MAPILLARY_TOKEN`, only for the exact door and a camera that faces it |
| 5. From above | vista aérea | Drawn by the page from the coordinates: the city's 2025 orthophoto in Rio, Esri World Imagery elsewhere, credited under the picture |
| None | map pin | No address, or one that could not be placed |

A site that refuses a photo is left alone for that run and its links stay. A slow server proves nothing, so the link
stays too. Verdicts are kept for about 30 days (dead links: 3), as hashes; no picture is stored.

## Coordinates

`geocode.py`, in this order: the IBGE's address register of the 2022 census (CNEFE, downloaded once and kept as an
index), the city of Rio's map of door numbers, then Nominatim (1 request every 1.2 s, answers kept).

- The street name must match, in the stated neighbourhood or beside it. A name used in several places, with no
  neighbourhood or CEP to settle it, gives nothing.
- A number missing from the register is placed at a neighbour's door only between two known doors less than 150 m apart,
  or up to 30 numbers from the last one.
- A neighbourhood-level position never gets an aerial view or a Street View button.

**Checked against the city's own map of doors** (random addresses in Rio, 24 Dec 2026):

| Precision | Compared | Typical error | Over 150 m |
|---|---|---|---|
| `numero` | 148 | 19 m | 2 |
| `proximo` | 49 | 21 m | 4 |

## Pictures inside editais

These PDFs name debtors, and many are scans, so a mistake could publish someone's CPF for good. Two gates:

1. Filters drop scanned pages, anything with more than 2 readable words, logos, plans, grey copies and letterheads.
2. What is left is only a **candidate**. The run's log prints its fingerprint. To look at it:
   `uv run python -m screener.photo_files URL_DO_EDITAL pasta/`. To publish it, add the fingerprint to
   `data/fotos-aprovadas.json`; the next refresh does the rest.

Tried on 24 Dec 2026 on 15 PDFs (properties without a photo, and a sample of others): no property photo in any of them.

## Decisions

- The page draws the aerial view itself, so nothing is copied from the city or from Esri, and it also replaces a photo that
  stops loading between two refreshes.
- A photo from a merged ad is labelled "anúncio": every merged ad is an ad of this property and is listed as a source.
- Photos count as "ilustrativa" when their site says so, even when they load well.
- LeilãoVip's file host refused us once, so its links are published unchecked.
- Coordinates and photo checks stop 4 hours into the run, whatever is left, so that the data is always published.
