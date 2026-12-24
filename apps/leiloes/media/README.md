# Demo video

A 60–90 s video in Brazilian Portuguese of the live tool, recorded from jplepecki.tech/tools/leiloes, in 16:9
(1920×1080) and 9:16 (1080×1920, its own layout, for phones). Every number is read from the live data and page when
the video is made.

The flow: problem → "Alto padrão Rio" → a Barra listing (type, appraisal, photos, occupancy) → the months slider
and the maximum bid → "Pedir matrícula" (tapped, without leaving the site) → caveat and address.

## Rerun

From the repo root (under 3 minutes on 24 cores):

```sh
source ~/work/tools/env.sh      # browser libraries for Playwright
node apps/leiloes/media/make-video.mjs    # optional: --voice cadu|faber|jeff, --listing ID
```

Needs: `npm ci`; a Python venv with `piper-tts`, `faster-whisper`, `imageio-ffmpeg` and `numpy`; the Piper voices.
The first run downloads the Whisper `small` model (free, MIT).

| Variable | Default |
|---|---|
| `VIDEO_DIR` | `~/work/video` (output; `build/` inside it is wiped on every run) |
| `VIDEO_PYTHON` | `$VIDEO_DIR/.venv/bin/python` |
| `VIDEO_VOICES` | `$VIDEO_DIR/voices` |

Output, in `VIDEO_DIR` (not committed), with `16x9` and `9x16` for each:
`leiloes-demo-*.mp4` (H.264 + AAC, under 25 MB), `-sem-voz.mp4` (captions, no audio), `.vtt`, `-poster.jpg`.

## The example listing

Chosen by rule among the Barra da Tijuca apartments and houses of "Alto padrão Rio": estimate with medium or high
confidence, appraisal, matrícula, cartório, a photo that loads, not stated as occupied. One priced R$ 4–15 million
comes first; if there is none, the highest price that meets the rest. The log line `facts` shows the choice
(`example`), how many met the rule (`fitting`) and whether it is in the range (`inRange`).

Among equals, a photo the page labels "site" comes before one labelled "Caixa" (usually the building or the street), and
"ilustrativa" comes last. Nothing is cropped, so a label the page
puts on a photo stays.

`--listing ID` forces one listing (same requirements, any neighbourhood with a chip; it may be occupied). If its
maximum bid is below the minimum at the first period, the narration says so before anything else.

## Hidden on purpose

In the recording only, by editing the page at capture time: the flat, block or house number is cut from addresses,
the "Complemento" row is removed, a matrícula number loses its last three digits, and the thumbnails of the other
listings are slightly blurred (some are adverts with the flat number printed in the picture). The example's own photos
stay sharp: look at them. The run stops if a flat or block number is still on screen as text.

## Slider frames

Each frame of the slider scene records the months and maximum bid the page shows, and its caption is drawn from that.
`check.py` then decodes both videos and fails the run if any frame's caption or phone picture disagrees.

## When the run stops

It fails, naming the scene and the step, if something it must show is missing: the preset or neighbourhood chip, a
listing that meets the rule, a card section, the slider, "Pedir matrícula", a tap that would miss, or a caption that
does not fit. It selects mostly by `data-` attributes and roles; keep `data-preset`, `data-hood`, `data-id`,
`data-section`, `data-row`, `data-state`, `data-hold`, `data-tip` and `data-order` on the page.
It warns if the video is outside 60–90 s (longer numbers make longer sentences).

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
Fonts and textures are the site's own (`src/assets/`). No music.

Each run speaks the script with all three and keeps the one the recogniser misreads least (then the pace nearest
160 words a minute). WER is the share of words heard differently from the script. It is a proxy:
**nobody has judged by ear whether any voice sounds natural.** `build/voice.json` has what was heard.

Rehearsal of 2026-12-23:

| Voice | WER | Words/min | Loudness | True peak | Clipped samples |
|---|---|---|---|---|---|
| cadu (used) | 5.7 % | 162.0 | −16.2 LUFS | −1.5 dBTP | 0 |
| faber | 6.2 % | 160.7 | −16.0 LUFS | −1.5 dBTP | 0 |
| jeff | 19.6 % | 163.1 | −16.6 LUFS | −1.5 dBTP | 0 |

Scores move a few points between runs, so `cadu` and `faber` can swap places.
Spellings changed for the voice only are in `RESPELL` in `voice.py`.
