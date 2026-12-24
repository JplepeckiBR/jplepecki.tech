"""Narration: synthesise the cues with every Piper voice, check them, keep the best one, mix the track.

    voice.py speak BUILD VOICES_DIR [voice]   reads BUILD/cues.json, writes BUILD/voice.json
    voice.py mix BUILD                        reads BUILD/timeline.json, writes BUILD/narration.wav
"""
import json
import re
import subprocess
import sys
import unicodedata
import wave
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import imageio_ffmpeg
import numpy as np

VOICES = ('cadu', 'faber', 'jeff')
TARGET_WPM = 160
LUFS = -16
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()
# Spelling given to the voice only, when the written word comes out wrong. Captions never change.
RESPELL = {'e a matrícula': 'e a matrícula,'}

UNITS = 'zero um dois três quatro cinco seis sete oito nove dez onze doze treze quatorze quinze dezesseis dezessete dezoito dezenove'.split()
TENS = '_ _ vinte trinta quarenta cinquenta sessenta setenta oitenta noventa'.split()
HUNDREDS = '_ cento duzentos trezentos quatrocentos quinhentos seiscentos setecentos oitocentos novecentos'.split()


def number_words(n: int) -> str:
    if n < 20:
        return UNITS[n]
    if n < 100:
        return TENS[n // 10] + (f' e {UNITS[n % 10]}' if n % 10 else '')
    if n == 100:
        return 'cem'
    if n < 1000:
        return HUNDREDS[n // 100] + (f' e {number_words(n % 100)}' if n % 100 else '')
    if n < 1_000_000:
        head, rest = divmod(n, 1000)
        out = 'mil' if head == 1 else f'{number_words(head)} mil'
        if rest:
            out += (' e ' if rest < 100 or rest % 100 == 0 else ' ') + number_words(rest)
        return out
    head, rest = divmod(n, 1_000_000)
    out = f"{number_words(head)} {'milhão' if head == 1 else 'milhões'}"
    last = rest // 1000 if rest % 1000 == 0 else rest
    joined = ' e' if (rest < 1000 or rest % 1000 == 0) and (last < 100 or last % 100 == 0) else ''
    return out + (f'{joined} {number_words(rest)}' if rest else '')


def words(text: str) -> list[str]:
    """Both sides of the comparison in the same shape: the recogniser writes digits where we wrote words."""
    text = text.lower().replace('1ª', 'primeira').replace('2ª', 'segunda').replace('3ª', 'terceira').replace('r$', ' ').replace('%', ' por cento ')
    text = re.sub(r'(?<=\d)\.(?=\d{3})', '', text)
    text = re.sub(r'(?<=\d),(?=\d)', ' vírgula ', text).replace('m²', 'metros quadrados')
    text = re.sub(r'\d+', lambda m: f' {number_words(int(m.group()))} ', text)
    text = unicodedata.normalize('NFC', text)
    return re.sub(r'[^\w ]', ' ', text).split()


def distance(a: list[str], b: list[str]) -> int:
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (x != y))
    return row[-1]


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path)) as f:
        return np.frombuffer(f.readframes(f.getnframes()), np.int16).astype(np.float32) / 32768, f.getframerate()


def write_wav(path: Path, samples: np.ndarray, rate: int) -> None:
    with wave.open(str(path), 'wb') as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(rate)
        f.writeframes((np.clip(samples, -1, 1) * 32767).astype(np.int16).tobytes())


def at_16k(path: str) -> np.ndarray:
    """What the recogniser takes. Decoded here, so it does not depend on PyAV's version."""
    raw = subprocess.run([FFMPEG, '-loglevel', 'error', '-i', path, '-f', 'f32le', '-ac', '1', '-ar', '16000', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def trim(samples: np.ndarray, rate: int) -> np.ndarray:
    loud = np.flatnonzero(np.abs(samples) > 0.01)
    pad = int(0.04 * rate)
    return samples[max(0, loud[0] - pad):loud[-1] + pad] if loud.size else samples


def synthesise(args):
    name, voices, build, cues = args
    from piper import PiperVoice, SynthesisConfig
    voice = PiperVoice.load(str(voices / f'pt_BR-{name}-medium.onnx'))
    out = build / 'voice' / name
    out.mkdir(parents=True, exist_ok=True)
    total_words = sum(len(words(c['say'])) for c in cues)

    def run(scale):
        seconds = 0
        files = []
        for cue in cues:
            text = cue['say']
            for plain, spoken in RESPELL.items():
                text = text.replace(plain, spoken)
            path = out / f"{cue['id']}.wav"
            with wave.open(str(path), 'wb') as f:
                voice.synthesize_wav(text, f, syn_config=SynthesisConfig(length_scale=scale, volume=0.9))
            samples, rate = read_wav(path)
            samples = trim(samples, rate)
            write_wav(path, samples, rate)
            seconds += len(samples) / rate
            files.append({'id': cue['id'], 'file': str(path), 'seconds': len(samples) / rate})
        return files, total_words / seconds * 60

    scale = 1.0
    files, wpm = run(scale)
    for _ in range(3):  # pace does not follow length_scale exactly: close in on it
        if abs(wpm - TARGET_WPM) <= 4:
            break
        scale *= wpm / TARGET_WPM
        files, wpm = run(scale)
    return name, {'files': files, 'wpm': round(wpm, 1), 'length_scale': round(scale, 3)}


def loudness(path: Path) -> dict:
    err = subprocess.run([FFMPEG, '-hide_banner', '-i', str(path), '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                         capture_output=True, text=True, check=True).stderr
    summary = err[err.rindex('Summary:'):]
    return {'lufs': float(re.search(r'I:\s+(-?[\d.]+)', summary)[1]),
            'true_peak_db': float(re.search(r'Peak:\s+(-?[\d.]+)', summary)[1])}


def normalise(source: Path, target: Path) -> None:
    """Two-pass loudnorm: measure, then apply one linear gain where the peaks allow it."""
    aim = f'loudnorm=I={LUFS}:TP=-1.5:LRA=11'
    err = subprocess.run([FFMPEG, '-hide_banner', '-i', str(source), '-af', f'{aim}:print_format=json', '-f', 'null', '-'],
                         capture_output=True, text=True, check=True).stderr
    m = json.loads(err[err.rindex('{'):err.rindex('}') + 1])
    measured = ':'.join(f'measured_{k}={m["input_" + v]}' for k, v in (('I', 'i'), ('TP', 'tp'), ('LRA', 'lra'), ('thresh', 'thresh')))
    subprocess.run([FFMPEG, '-hide_banner', '-loglevel', 'error', '-y', '-i', str(source), '-af',
                    f'{aim}:{measured}:offset={m["target_offset"]}:linear=true', '-ar', '48000', str(target)], check=True)


def speak(build: Path, voices: Path, only: str | None) -> None:
    from faster_whisper import WhisperModel
    cues = json.loads((build / 'cues.json').read_text())
    with ProcessPoolExecutor() as pool:
        takes = dict(pool.map(synthesise, [(n, voices, build, cues) for n in VOICES]))
    model = WhisperModel('small', device='cpu', compute_type='int8', cpu_threads=8, num_workers=3)

    def check(name):
        take = takes[name]
        errors = total = 0
        take['heard'] = []
        clipped = 0
        joined = []
        for cue, item in zip(cues, take['files']):
            segments, _ = model.transcribe(at_16k(item['file']), language='pt', beam_size=5, temperature=0,
                                           condition_on_previous_text=False)
            heard = ' '.join(s.text.strip() for s in segments)
            ref, got = words(cue['say']), words(heard)
            wrong = distance(ref, got)
            errors += wrong
            total += len(ref)
            if wrong:
                take['heard'].append({'id': cue['id'], 'wanted': cue['say'], 'heard': heard})
            samples, rate = read_wav(Path(item['file']))
            clipped += int(np.sum(np.abs(samples) >= 0.999))
            joined += [samples, np.zeros(int(0.25 * rate), np.float32)]
        take['wer'] = round(errors / total * 100, 1)
        take['clipped_samples'] = clipped
        take['words'] = total
        raw, norm = build / 'voice' / f'{name}.wav', build / 'voice' / f'{name}-norm.wav'
        write_wav(raw, np.concatenate(joined), rate)
        normalise(raw, norm)
        take.update(loudness(norm))

    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as pool:
        list(pool.map(check, VOICES))
    best = only or min(VOICES, key=lambda n: (takes[n]['wer'], abs(takes[n]['wpm'] - TARGET_WPM)))
    (build / 'voice.json').write_text(json.dumps({'best': best, 'takes': takes}, ensure_ascii=False, indent=1))


def mix(build: Path) -> None:
    timeline = json.loads((build / 'timeline.json').read_text())
    rate = read_wav(Path(timeline['cues'][0]['file']))[1]
    track = np.zeros(int(timeline['seconds'] * rate), np.float32)
    for cue in timeline['cues']:
        samples, _ = read_wav(Path(cue['file']))
        start = int(cue['start'] * rate)
        track[start:start + len(samples)] += samples[:len(track) - start]
    write_wav(build / 'mix-raw.wav', track, rate)
    normalise(build / 'mix-raw.wav', build / 'narration.wav')
    samples, _ = read_wav(build / 'narration.wav')
    result = loudness(build / 'narration.wav') | {'clipped_samples': int(np.sum(np.abs(samples) >= 0.999))}
    (build / 'mix.json').write_text(json.dumps(result))


if __name__ == '__main__':
    if sys.argv[1] == 'speak':
        speak(Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4] if len(sys.argv) > 4 else None)
    else:
        mix(Path(sys.argv[2]))
