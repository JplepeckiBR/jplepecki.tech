# Leilões, third round: more sites, more photos, final video

Started 23 Dec 2026, 20:16 (New York). Items 10, 11 and 12 of the brief. The other session's log is `PROGRESS.md`.

**Next step if this stops:** see the first row that is not done.

| # | Item | State |
|---|---|---|
| 11 | Photos with their source written on them | built, in the pull request of `leiloes/round3-photos`; live after the next data refresh |
| 10 | Sites whose rules name only AI crawlers | Alexandro, Ricart, Fábio and Gilson read; LeilãoVip, D1Lance, Saraiva and others in progress |
| 12 | Final video | waits for the photos to be live, and for the recording script from the other session (`leiloes/add-video`) |

## Photos

Open listings with a photo link, on the data of 24 Dec 2026, 01:08 UTC (5,500 listings):

| Source | Before | After |
|---|---|---|
| Caixa (5,029) | 196 | 5,029 |
| Everything else (471) | 445 | 445 |
| **All (5,500)** | **641 (12%)** | **5,474 (99.5%)** |

- **Caixa:** its property pages answer scripts with a bot check, so they are not read. Its photo files open normally
  and are named after the property number. The page links them; the scraper does not download them.
- **One photo per property**, nearly always the building from the street. Flats are therefore labelled "prédio".
- **Banco do Brasil** says its photos are illustrative, so they are labelled "ilustrativa".
- **When a photo does not load,** the card tries the next one and then offers a map link for the street.

Tried and left out:

- **Photos inside editais:** the 8 Paulo Botelho notices are web pages with no photo of the lot, and the one PDF holds only a small logo.
- **Other lots' photos:** Paulo Botelho's pages show photos of neighbouring lots. They are not used.
- **Street photos:** Mapillary needs an access key, and KartaView's API certificate is invalid.
- **Map and aerial thumbnails, Street View by coordinates:** both need coordinates. The free geocoders (Nominatim, Photon)
  do not allow robots on their search, so the link searches Google Maps by address instead.

## Sites

- **The rule changed:** a robots.txt that shuts out only named AI crawlers no longer stops the scraper, which still
  names itself, waits 3 s between requests and obeys every rule for all robots.
- **Added under this rule:** Alexandro, Ricart, Fábio, Gilson (nothing in RJ today).
- **Refused with HTTP 403, so left out:** Cravo, Machado, Daniel Garcia.
- **Nothing listed:** Maurício Mariz.

## Decisions

- An appraisal exactly ten times the minimum bid is dropped as a typing error (Ricart: R$ 8.5 million against a R$ 850,000 minimum).
