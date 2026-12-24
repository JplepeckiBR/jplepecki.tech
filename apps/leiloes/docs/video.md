# Demo video on the buyer's profile (brief, item 20)

**Status:** filmed on 24 December 2026 on the live page with the data of 15:08 UTC, with the renovation default of that day
(R$ 1,200/m²). The default is now R$ 2,000 (item 22), so the page shows lower maximums for the example: R$ 2.05, 2.81 and
1.43 million at 24, 12 and 36 months. The page says so under the video.

The first video used a 121 m² flat in Flamengo (R$ 555,000) because no Barra listing that fitted its maximum survived
reading its notice (`round3.md`). That is not this buyer's market. The new one opens on Hoje with the profile (R$ 4 to 15
million, 15 neighbourhoods) and shows a home from it, even though none fits.

## What it says, and why

- **Nothing fits today, and it says so.** On 24 December none of the 8 homes in the profile was within its maximum; 5 had
  no estimate. The narration gives both numbers.
- **The example is a 631 m² house in Barra da Tijuca** (`3cb8777d1b85`), a direct sale at R$ 4.5 million. It isn't
  presented as a deal. At 24 months the maximum is about R$ 2.5 million, at 12 months R$ 3.3 million, at 36 months
  R$ 1.9 million, so no period on the slider makes the price fit, and the narration says that.
- **Its warnings are told.** The seizures cover 63.70% of the house (round 3 ruled it out for that as a listing that
  fits). The narration says the seizure covers only a part and that the estimate has low confidence.
- **"Por proposta":** the notice describes a direct sale by offers, never below the minimum a court or authority set. So the
  narration says neither "auction" nor "fixed price".
- **The minimum isn't enough at first:** the notice says that in the first 30 days only an offer at the full appraisal
  (R$ 6 million) closes the sale; after that the best offer wins, from R$ 4.5 million up. The narration says it (`--early 30`).
- **The house number** in the first photo is blurred in the recording (`--cover`). The page itself is unchanged.

Other profile homes looked at: the Leblon flat `7beb76759e97` has a dead ad; the 313 m² Barra penthouse
`0e653ccdca2c` and the 484 m² one `2a48d368753f` have no estimate; the Ipanema flat `712c35e93e52` has no matrícula.

## Record again

`source /home/joaol/work/tools/env.sh`, then
`node apps/leiloes/media/make-video.mjs --voice faber --listing 3cb8777d1b85 --cover 0.505,0.78,0.09,0.12 --early 30`. Details in `media/README.md`.

**Not judged by ear.** The words were checked with a speech recogniser, which mishears a few of them ("bairros", "imóveis").
