# Leilões, third round: more sites, more photos, final video

Started 23 Dec 2026, 20:16 (New York). Items 10, 11 and 12 of the brief. The other session's log is `PROGRESS.md`.

**Next step if this stops:** the video is rehearsed on the live site with the data of 24 Dec 2026, 06:59 UTC (87.8 s) and
reviewed; the review's points are fixed. It waits for one fix on the page (redesign session): the neighbourhood filter ignores
the city, so a house in Flamengo, Maricá, is counted in Alto padrão (73 instead of 72) and in Flamengo (5 instead of 4). The
script refuses to film until that is right. Then: final take, copy the files, PR of `leiloes/round3-video`, check of the live page.

**The example is a 121 m² flat in Flamengo, not Barra as the brief asks.** No Barra listing that fits its maximum bid survived a
full reading of its court notice. This one's notice was read on 24 Dec: whole flat, empty according to the doorman, debts paid
from the price, appraised in July 2026. It is shown as an example of the calculation, not as a good deal: at 24 months the
maximum (R$ 554,906) is practically the minimum of the second date (R$ 555,000); 36 months gives R$ 444,044, 12 months R$ 678,398.
To record again: `source /home/joaol/work/tools/env.sh && node apps/leiloes/media/make-video.mjs --voice faber --listing e0e6640b9bae`,
and copy `leiloes-demo-{9x16,16x9}.mp4`, `leiloes-demo-9x16.vtt` and `leiloes-demo-9x16-poster.jpg` into `apps/leiloes/media/`
(the site does not build without them).
Ruled out: `df853eecf536` (2022 appraisal will be updated; perhaps only rights to the flat are seized), `3cb8777d1b85`
(seizures cover 63.70%), `403249e01e95` (people live there), `8e3aed03b953` (rented out), `284ca9c4b6f0` (perhaps occupied),
`31bc62ed59e5` (another court auctioned it in December, result unknown; it has residents and no photo).

| # | Item | State |
|---|---|---|
| 11 | Photos with their source written on them | live (PR 25) |
| 10 | Sites whose rules name only AI crawlers | live (PR 25) |
| 12 | Final video | rehearsed and reviewed; waits for the city fix in the neighbourhood filter |

## Photos

Open listings with a photo link, on the data of 24 Dec 2026, 01:08 UTC (5,500 listings):

| Source | Before | After |
|---|---|---|
| Caixa (5,029) | 196 | 5,029 |
| Everything else (471) | 445 | 445 |
| **All (5,500)** | **641 (12%)** | **5,474 (99.5%)** |

Live since the refresh deployed on 24 Dec 2026, 03:32 UTC: 5,629 of 5,659 open properties have a photo link (99.5%): all 5,029
from Caixa and 600 of the other 630. All the new sites answered.

- **Caixa:** its property pages answer scripts with a bot check, so they are not read. Its photo files open normally
  and are named after the property number. The page links them; the scraper does not download them.
- **Checked:** 100 of 100 random property numbers had a photo. Nearly all show the building or gate from the street;
  2 of 66 viewed were maps. The label is therefore "Caixa", with a note saying so.
- **"Ilustrativa":** Banco do Brasil, Leiloeiro Público, D1Lance, Alexandro, Ricart and most LeilãoVip pages say their
  pictures are only illustrative, and so does the label.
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
- **Added under this rule:** LeilãoVip (44 lots in RJ), D1Lance (16), Alexandro (16, one open), Ricart (2), Fábio (2),
  Gilson (none in RJ today).
- **Also added; their rules never barred us:** Leiloeiro Público (121), Sold (31).
- **Nothing in RJ:** Saraiva, GP. **Needs an API key, so left out:** Brame.
- **LeilãoVip's file host** refused one request (HTTP 403). Nothing more was fetched from it by hand, and its signed,
  expiring photo links are not published.
- **Refused with HTTP 403, so left out:** Cravo, Machado, Daniel Garcia.
- **Nothing listed:** Maurício Mariz.

## Decisions

- Sublime was read and dropped: its nine lots are all on Sold, with better dates and areas.
- Test merge of the published auctioneer listings with the new ones: 1,413 ads became 923 properties, with 12 pairs still
  suspect. Those stay apart: a wrong merge is worse than a repeat.
- LeilãoVip answered "too many requests" once, after repeated test runs. Testing went on from the saved copy.
- Two sites asking the same price to the cent on one street count as one property when a single detail differs
  (house number, area or matrícula). It merged 4 pairs that LeilãoVip and D1Lance share.
- An appraisal exactly ten times the minimum bid is dropped as a typing error (Ricart: R$ 8.5 million against a R$ 850,000 minimum).
