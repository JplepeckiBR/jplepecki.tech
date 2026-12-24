# Demo video

A 60–90 s video in Brazilian Portuguese of the live tool, recorded from jplepecki.tech/tools/leiloes, in 16:9
(1920×1080) and 9:16 (1080×1920, its own layout, for phones). Every number is read from the live data and page when
the video is made.

The flow: problem → Hoje on the buyer's profile (how many are open, how many fit) → a Barra or Leblon home tapped there →
type of sale, appraisal, occupancy and its warning → the maximum and the months slider → "Pedir matrícula" (tapped, without
leaving the site) → caveat and address. When nothing in the profile fits, the narration says so, and when no period on the
slider makes the price fit, it says that too.

## Set up, once

Needs Linux (or WSL), Node 24, Python 3.10 or later (tested with 3.12), about 2 GB of disk and network access.
From the repo root:

```sh
npm ci
npx playwright install --with-deps chromium    # the browser and its system libraries (asks for sudo)
python3 -m venv ~/work/video/.venv
~/work/video/.venv/bin/pip install piper-tts==1.9.2 faster-whisper==1.2.1 imageio-ffmpeg numpy
~/work/video/.venv/bin/python -m piper.download_voices --data-dir ~/work/video/voices \
  pt_BR-cadu-medium pt_BR-faber-medium pt_BR-jeff-medium
```

That leaves `pt_BR-<name>-medium.onnx` and `.onnx.json` in `voices/`. ffmpeg comes with `imageio-ffmpeg`. The first
run downloads the Whisper `small` model (free, MIT).

## Rerun

From the repo root (about 3 minutes on 24 cores):

```sh
node apps/leiloes/media/make-video.mjs    # optional: --voice cadu|faber|jeff, --listing ID, --cover X,Y,W,H, --early DAYS
```

| Variable | Default |
|---|---|
| `VIDEO_DIR` | `~/work/video` (output; `build/` inside it is wiped on every run) |
| `VIDEO_PYTHON` | `$VIDEO_DIR/.venv/bin/python` |
| `VIDEO_VOICES` | `$VIDEO_DIR/voices` |
| `VIDEO_SITE` | the live page; set it to record a locally served build |

Output, in `VIDEO_DIR` (not committed), with `16x9` and `9x16` for each:
`leiloes-demo-*.mp4` (H.264 + AAC, under 25 MB), `-sem-voz.mp4` (captions, no audio), `.vtt`, `-poster.jpg`.

## The example listing

The first card on Hoje that is a home in Barra da Tijuca or Leblon with an estimate, appraisal, matrícula, cartório and a
photo that loads. Its warnings are allowed when the script has a sentence for them (`ALERTS` in `make-video.mjs`); one it
can't explain rules the listing out. The log line `facts` shows the choice (`example`), how many are in the profile
(`followed`), fit (`fitting`) and have no estimate (`unpriced`), and whether no period makes it fit (`never`).

`--listing ID` forces another card of Hoje (same requirements, any neighbourhood). If its
maximum bid is below the minimum at the first period, the narration says so before anything else; when the two are the
same to the thousand, it says there is no room to bid higher, then shows a slower sale and a faster one.

**Read the court notice of the chosen listing before the final take:** people living there, a share, seizures, appeals. The
data misses some of these. `--appraised YEAR` makes the narration say that the appraisal is from that year and will be
updated, so the minimum may rise; use it when the notice says so.

## Hidden on purpose

In the recording only, by editing the page at capture time: every address is cut to its street name (no house, flat,
block or lot number), the complement, condominium, CEP and court case rows are removed, a matrícula number loses its last three
digits, the floating explanation boxes stay shut, and the thumbnails of the other listings are slightly blurred (some
are adverts with the flat number printed in the picture). The example's own photos stay sharp: look at them. If the first
one shows a house number, `--cover X,Y,W,H` (fractions of the picture) blurs that part.

`--early DAYS`: use it when the notice says that in the first DAYS days only an offer at the full appraisal closes the
sale. Without that sentence the minimum price alone would mislead. Before
each frame the run stops if a number follows a street name on screen (names such as "Rua 24 de Maio" pass) or if a
box is open. The rules are in `address.mjs`.

## Slider frames

Each frame of the slider scene records the months and maximum bid the page shows, and its caption is drawn from that.
`check.py` then decodes both videos and fails the run if any frame's caption or phone picture disagrees.

Tests of the address and bidding-round rules: `node --test apps/leiloes/media/media.test.mjs`.

## When the run stops

It fails, naming the scene and the step, rather than showing something else:

- something is missing: the profile or a listing that meets the rule on Hoje, a section, its photos, the slider,
  "Pedir matrícula"; or a tap would miss, or a caption does not fit;
- a photo on screen did not load;
- the page's text disagrees with the data on minimum bids, appraisal, area, sale type or occupancy;
- a narrated maximum bid differs from what the slider was recorded showing;
- the video would be shorter than 60 s or longer than 90 s (longer numbers and two bidding rounds make longer
  sentences).

It selects mostly by `data-` attributes and roles; keep `data-hoje`, `data-profile-line`,
`data-unpriced`, `data-id`, `data-section`, `data-row`, `data-max`, `data-registry` and `data-order` on the page,
and the classes `lx-stat`, `lx-list`, `lx-head`, `lx-hero__cell`, `lx-hero__conf`, `lx-detail__title`, `lx-detail__line`, `lx-meta`, `lx-tags`, `lx-tile`, `lx-flags`, `lx-math`,
`lx-hero__slider`, `lx-hero__max` and `lx-hero__rounds`.

## Check before sending, frame by frame

Play both files with sound. Then step through them (in VLC, `E` moves one frame) or make a contact sheet:

```sh
ffmpeg -i leiloes-demo-9x16.mp4 -vf "fps=1/3,scale=270:480,tile=8x4" -frames:v 1 sheet.png
```

- The listing: its price, area, type and appraisal match the narration. Look at the photo (no people, no number
  plates, no auctioneer advertising you would not show) and that no flat number shows, in the text or in the picture.
- Occupancy: what is said matches the "Riscos" section on screen.
- Slider: the card's maximum-bid box stays in view; the big figures match it at 24, 36 and 48 months, and "cai/sobe" matches them.
- Each tap lands on its button and the yellow ring is on the thing being said.
- No caption is cut, overlaps the phone or has a typo; the end card stays at least 3 s.
- The photos on the cards are new: check that nothing on the first screens is unsuitable.
- Listen for Leblon, matrícula, edital and the numbers.

## Voices

[Piper](https://github.com/OHF-Voice/piper1-gpl) (GPL-3.0, used as a tool, not shipped), voices `pt_BR` medium:
`cadu`, `faber`, `jeff`. Their training datasets are CC0 ([OHF voice datasets](https://github.com/OHF-Voice/voice-datasets)).
Speech recognition for the check: [faster-whisper](https://github.com/SYSTRAN/faster-whisper), model `small`.
Fonts are the site's own, Source Serif 4 and JetBrains Mono, both under the SIL Open Font License 1.1 (OFL; texts in
`src/assets/fonts/`). Textures are the site's own (`src/assets/textures/`). No music.

Each run speaks the script with all three and keeps the one the recogniser misreads least (then the pace nearest
160 words a minute). WER is the share of words heard differently from the script. It is a proxy:
**nobody has judged by ear whether any voice sounds natural.** `build/voice.json` has what was heard.

Rehearsal of 2026-12-23:

| Voice | WER | Words/min | Loudness | True peak | Clipped samples |
|---|---|---|---|---|---|
| cadu | 7.4 % | 160.8 | −16.3 LUFS | −1.5 dBTP | 0 |
| faber (used) | 4.2 % | 161.8 | −16.0 LUFS | −1.5 dBTP | 0 |
| jeff | 11.1 % | 163.9 | −16.6 LUFS | −1.5 dBTP | 0 |

Scores move a few points between runs, so `cadu` and `faber` can swap places.
Spellings changed for the voice only are in `RESPELL` in `voice.py`.
