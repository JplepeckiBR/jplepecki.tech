"""Proves the composed video agrees with itself while the slider moves.

    check.py BUILD    reads BUILD/slider.json; exits non-zero at the first frame that disagrees

For every frame of the slider scene, in both formats: the caption sheet on screen gives the months and maximum bid read
from the page in that frame, and the composed picture really shows that sheet and that phone frame.
"""
import json
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg
import numpy as np

FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
FADE = 8  # frames of the 0.25 s fade


def gray(source: list[str], filters: str, width: int, height: int) -> np.ndarray:
    raw = subprocess.run([FFMPEG, '-nostdin', '-loglevel', 'error', *source, '-vf', f'format=gray,{filters}',  # gray first: a colour crop rounds odd sizes
                          '-fps_mode', 'passthrough', '-f', 'rawvideo', '-'], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, height, width).astype(np.float32)


def check(name: str, states: list[dict], take: dict) -> None:
    def fail(frame: int, what: str):
        sys.exit(f'slider check, {name}, frame {frame}: {what}')

    # Everything is compared at half size, which keeps the figures legible and decodes each video once.
    width, height = take['size']
    half = (width // 2, height // 2)
    video = gray(['-i', take['segment']], f'scale={half[0]}:{half[1]}', *half)
    x, y, w, h = (take['phone'][k] // 2 for k in 'xywh')
    inset = 30  # the bezel's rounded corners cover the top and bottom of the screen
    captured = gray(['-framerate', '30', '-i', f"{take['frames']}/%05d.jpg"],
                    f'scale={w * 2}:{h * 2}:flags=lanczos,scale={w}:{h}', w, h)
    if not len(video) == len(captured) == len(states):
        fail(0, f'{len(video)} frames composed, {len(captured)} captured, {len(states)} states')
    phone = video[:, y + inset:y + h - inset, x:x + w]
    captured = captured[:, inset:h - inset]

    sheets = take['sheets']
    pictures = []
    for sheet in sheets:
        cx, cy, cw, ch = (sheet['box'][k] // 2 for k in 'xywh')
        area = (slice(cy + 1, cy + ch - 1), slice(cx + 1, cx + cw - 1))
        pictures.append((area, gray(['-i', sheet['file']], f'scale={half[0]}:{half[1]}', *half)[0][area]))
    said = lambda s: (s['months'], s['maximum'], s['text'])

    for n, state in enumerate(states):
        current = [i for i, s in enumerate(sheets) if s['from'] <= n < s['to']]
        if len(current) != 1:
            fail(n, f'{len(current)} captions on screen')
        sheet = sheets[current[0]]
        if (sheet['months'], sheet['maximum']) != (state['months'], state['maximum']):
            fail(n, f"caption says {sheet['months']} months, {sheet['maximum']}; page says {state['months']}, {state['maximum']}")
        if n < FADE:  # the scene fades in from the mat: nothing to read yet, and nothing moves
            if state != states[FADE]:
                fail(n, 'the figures change during the fade')
            continue
        errors = [float(((video[n][area] - image) ** 2).mean()) for area, image in pictures]
        shown = sheets[int(np.argmin(errors))]
        if said(shown) != said(sheet):
            fail(n, f'the picture shows the caption for {said(shown)}, not {said(sheet)}')
        near = [float(((phone[n] - captured[k]) ** 2).mean()) for k in (n - 1, n, n + 1) if 0 <= k < len(captured)]
        if float(((phone[n] - captured[n]) ** 2).mean()) > min(near) + 0.5:
            fail(n, 'the phone shows a neighbouring frame, not this one')


if __name__ == '__main__':
    data = json.loads((Path(sys.argv[1]) / 'slider.json').read_text())
    for name, take in data['formats'].items():
        check(name, data['states'], take)
    print(f"slider check: {len(data['states'])} frames agree in {', '.join(data['formats'])}")
