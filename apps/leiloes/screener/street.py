"""Stage 6: Mapillary's street photos (CC BY-SA 4.0, faces and plates blurred by them), only with MAPILLARY_TOKEN.
"rua" is a picture whose camera faces the very door; "rua_proxima" one from the same street, up to NEARBY metres away.

Its links expire, so the picture is copied, without its metadata. The copies live in the cache and go to the branch
leiloes-data as fotos/mapillary-<id>.jpg, with fotos/CREDITOS.txt.
"""
import hashlib
import io
import json
import math
import queue
import re
import sqlite3
import threading
import time
from collections import Counter
from pathlib import Path

from PIL import Image, ImageStat

from . import streets
from .geocode import PRECISE, _load, _save, _spellings, metres, names_in
from .http import Blocked
from .photos import _set, judge, stage

BASE = "https://jplepecki.tech/data/leiloes/fotos/"
MAX_SIDE = 960
MAPILLARY = "https://graph.mapillary.com/images"
STREET_REACH = 40  # metres from the door to a camera that shows it
NEARBY = 50  # the same, for any picture of the street
ON_LINE = 12  # metres from a point of the street to a camera that stands on it
TRIES = 3  # pictures opened for one door and label
WORKERS = 4  # the API allows far more
RULES = 2  # raise it when the choice changes, so that every place is asked about again
LABELS = ("rua", "rua_proxima")
YEAR = 31_557_600


def clean(image: Image.Image) -> bytes:
    """A smaller JPEG with nothing but the pixels."""
    plain = Image.new("RGB", image.size, "white")
    plain.paste(image.convert("RGB"))
    plain.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    plain.save(out, "JPEG", quality=74, optimize=True)
    return out.getvalue()


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(f".{threading.get_ident()}.tmp")  # two doors can choose one picture at the same time
    temp.write_bytes(data)
    temp.replace(path)


def turn(camera: tuple[float, float], angle: float, door: tuple[float, float]) -> float:
    """Degrees between where the camera looks and the door."""
    north, east = door[0] - camera[0], (door[1] - camera[1]) * math.cos(math.radians(door[0]))
    bearing = math.degrees(math.atan2(east, north)) % 360
    return abs((bearing - angle + 180) % 360 - 180)


def _camera(image: dict) -> tuple[float, float] | None:
    spot = (image.get("computed_geometry") or image.get("geometry") or {}).get("coordinates")
    return (spot[1], spot[0]) if spot else None


def daylight(taken: float | None) -> bool:
    """Taken between 6 and 18 h in Rio, three hours behind UTC; a picture without a time gets its turn."""
    return not taken or 6 <= (taken / 3_600_000 - 3) % 24 < 18


def _angle(image: dict) -> tuple[float | None, bool]:
    """Where the camera looks, and whether the phone's compass and Mapillary's own reckoning agree on it."""
    reckoned, compass = image.get("computed_compass_angle"), image.get("compass_angle")
    if reckoned is None:
        return compass, False
    return reckoned, compass is None or abs((reckoned - compass + 180) % 360 - 180) <= 60


def rank(images: list[dict], door: tuple[float, float], exact: bool, same_street=lambda camera: True,
         second: tuple[float, float] | None = None) -> list[tuple[dict, str]]:
    """The pictures worth trying, best first, each with its label. "rua": the camera faces the very door from close by,
    by both registers of doors: they stand some 17 m apart, as far as the camera from the house, so one alone proves
    nothing. "rua_proxima": the other pictures of the same street, those that face the one known door first."""
    front, near = [], []
    for i in images:
        camera, (angle, sure) = _camera(i), _angle(i)
        if not camera or angle is None or i.get("is_pano") or not i.get("thumb_1024_url"):
            continue
        away, off = metres(camera, door), turn(camera, angle, door)
        if away > NEARBY or not daylight(i.get("captured_at")):
            continue
        # How near it is and how straight it looks at the door, as most cameras look down the road; then its age.
        score = away + 0.8 * off + 1.5 * max(0.0, (time.time() - (i.get("captured_at") or 0) / 1000) / YEAR)
        cone = 45 if i.get("camera_type") == "fisheye" else 28
        if exact and sure and 4 <= away <= STREET_REACH and off <= cone:
            if second and 4 <= metres(camera, second) <= STREET_REACH and turn(camera, angle, second) <= cone:
                front.append((score, i))
            else:
                near.append((score - 100, i))
        elif off <= 100 or away < 4:  # a picture that looks away from the address says nothing of it
            near.append((score, i))
    found = [(i, label) for some, label in ((front, "rua"), (near, "rua_proxima"))
             for _, i in sorted(some, key=lambda pair: pair[0])[:40] if same_street(_camera(i))]
    # Not more than TRIES downloads for one door, and always a turn for the second label.
    return [x for label in LABELS for x in [f for f in found if f[1] == label][:TRIES]]


class Ways:
    """Which street a camera stands on, from the doors around it (the index of geocode.py)."""

    def __init__(self, index: Path | None):
        self.db = None
        if index and Path(index).is_file():
            db = sqlite3.connect(index)
            db.execute("CREATE INDEX IF NOT EXISTS by_spot ON door (lat, lon, street)")
            db.commit()
            db.close()
            self.db = sqlite3.connect(f"file:{index}?mode=ro", uri=True, check_same_thread=False)

    def _around(self, spot: tuple[float, float], reach: float) -> list[tuple[float, str]]:
        """[(metres, street)] of the doors near a spot."""
        dy = reach / 111_320
        dx = dy / math.cos(math.radians(spot[0]))
        rows = self.db.execute(
            "SELECT d.lat, d.lon, s.name FROM door d JOIN street s ON s.id = d.street WHERE d.lat BETWEEN ? AND ? "
            "AND d.lon BETWEEN ? AND ?", (spot[0] - dy, spot[0] + dy, spot[1] - dx, spot[1] + dx))
        return [(away, name) for lat, lon, name in rows if (away := metres(spot, (lat, lon))) <= reach]

    def tester(self, record: dict):
        """A test of cameras: does this one stand on the listing's street?"""
        spot = record["geo"]["lat"], record["geo"]["lon"]
        middle = record["geo"]["precision"] == "rua"
        names = {n for a in names_in(record.get("address", "")) for n in _spellings(streets.of_address(a))} - {""}

        def on_it(camera: tuple[float, float]) -> bool:
            if middle and metres(camera, spot) <= ON_LINE:
                return True  # the position is itself a point of the street
            if not self.db:
                return False
            around = self._around(camera, NEARBY)
            own = min((away for away, name in around if name in names), default=None)
            return own is not None and own <= min(away for away, _ in around) + 5
        return on_it


def from_the_street(records: list[dict], client, folder: Path, deadline: float, token: str, index: Path | None = None) -> dict:
    """Add a street photo, after the ad's own, to every record with a position good enough. Returns counts."""
    known, now = _load(folder / "mapillary.json"), time.time()
    ways, stop, tally = Ways(index), threading.Event(), Counter()
    places: dict[str, list[dict]] = {}
    # The dearest first: it is what the buyer looks at, should the time run out.
    for record in sorted(records, key=lambda r: -(r.get("price") or 0)):
        if (geo := record.get("geo") or {}).get("precision") in PRECISE:
            name = streets.of_address(record.get("address", ""))
            digest = hashlib.sha256(name.encode()).hexdigest()[:6]
            places.setdefault(f"{geo['lat']:.6f},{geo['lon']:.6f},{geo['precision']},{geo.get('source')},{geo.get('door')},{digest}", []).append(record)

    def fine(entry) -> bool:
        return not entry["file"] or (folder / "fotos" / f"{entry['file']}.jpg").exists()

    wanted = []
    for place, group in places.items():
        entry = known.get(place)
        if not isinstance(entry, dict) or entry.get("v") != RULES or now - entry["asked"] > 90 * 86400 or not fine(entry):
            geo = group[0]["geo"]
            # A place Nominatim gave may be the road, not the door (docs/photos.md).
            exact = geo["precision"] == "numero" and geo.get("source") != "nominatim"
            wanted.append((place, (geo["lat"], geo["lon"]), exact, ways.tester(group[0]),
                           tuple(geo["door"]) if geo.get("door") else None))
    asked: queue.SimpleQueue = queue.SimpleQueue()
    for item in wanted:
        asked.put(item)
    lock = threading.Lock()  # one thread at a time for the index and the answers

    def work() -> None:
        while not stop.is_set() and time.monotonic() < deadline:
            try:
                place, door, exact, on_it, second = asked.get_nowait()
            except queue.Empty:
                return
            try:
                images = _images(client, door, token)
                with lock:
                    choices = rank(images, door, exact, on_it, second)
                entry = _first_good(client, folder, choices)
                if not entry["file"] and not ways.db:
                    continue  # without the index no camera passes the test of the street: that is no answer
                with lock:
                    known[place] = entry | {"asked": int(now), "v": RULES}
            except Blocked as e:
                print(f"street: {e}", flush=True)
                stop.set()
            except Exception as e:  # one door that fails leaves the others their turn; no message, it may quote a link
                with lock:
                    tally[type(e).__name__] += 1

    threads = [threading.Thread(target=work, daemon=True) for _ in range(WORKERS)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(max(0.0, deadline + 60 - time.monotonic()))
    with lock:
        settled = dict(known)
    for place, group in places.items():
        entry = settled.get(place)
        if not isinstance(entry, dict) or not entry.get("file") or not fine(entry):
            tally["sem"] += len(group)
            continue
        tally[entry["label"]] += len(group)
        url = f"{BASE}{entry['file']}.jpg"
        for record in group:
            record["photos"] = [*record.get("photos", []), url]
            for field, value in (("photo_sources", entry["label"]), ("photo_authors", entry["author"]), ("photo_dates", entry["date"])):
                if value:
                    record[field] = {**record.get(field, {}), url: value}
    _save(folder / "mapillary.json", {k: v for k, v in settled.items()
                                      if isinstance(v, dict) and (k in places or now - v["asked"] < 90 * 86400)})
    print(f"street: {len(places)} places, {len(wanted)} to ask, {asked.qsize()} left for the next run, {dict(tally)}", flush=True)
    return dict(tally)


def _answer(client, url: str, **more) -> bytes:
    """Mapillary's answer, within 30 seconds and 10 MB."""
    started, data = time.monotonic(), bytearray()
    with client.http.stream("GET", url, timeout=20, **more) as r:
        if r.status_code in (401, 403, 429):
            raise Blocked(f"Mapillary: HTTP {r.status_code}")
        r.raise_for_status()
        for block in r.iter_bytes():
            data += block
            if len(data) > 10_000_000 or time.monotonic() - started > 30:
                raise ValueError("too large or too slow")
    return bytes(data)


def _images(client, door: tuple[float, float], token: str) -> list[dict]:
    dy = NEARBY / 111_320
    dx = dy / math.cos(math.radians(door[0]))
    answer = _answer(client, MAPILLARY, headers={"Authorization": f"OAuth {token}"}, params={
        "bbox": f"{door[1] - dx:.6f},{door[0] - dy:.6f},{door[1] + dx:.6f},{door[0] + dy:.6f}", "limit": 1000,
        "fields": "id,computed_geometry,geometry,computed_compass_angle,compass_angle,captured_at,is_pano,camera_type,"
                  "thumb_1024_url,creator"})
    return json.loads(answer).get("data", [])


def _first_good(client, folder: Path, choices: list[tuple[dict, str]]) -> dict:
    """The first of the pictures that is one, copied: its file name, author, date and label; all empty when none is."""
    for image, label in choices:
        picture = _answer(client, image["thumb_1024_url"])
        if judge(picture) != "ok" or dark(picture):
            continue
        name = f"mapillary-{re.sub(r'[^0-9]', '', str(image['id']))}"
        with Image.open(io.BytesIO(picture)) as opened:
            _write(folder / "fotos" / f"{name}.jpg", clean(opened))
        taken = image.get("captured_at")
        return {"file": name, "label": label, "author": str((image.get("creator") or {}).get("username") or ""),
                "date": time.strftime("%Y-%m", time.gmtime(taken / 1000)) if taken else ""}
    return {"file": "", "label": "", "author": "", "date": ""}


def dark(data: bytes) -> bool:
    """Taken at night, or with the lens covered."""
    with Image.open(io.BytesIO(data)) as image:
        image.draft("L", (160, 160))
        return ImageStat.Stat(image.convert("L")).mean[0] < 45


def publish(records: list[dict], folder: Path, out: Path) -> int:
    """Copy the pictures the records point at to the output, and nothing else. Links to pictures there are no more leave
    the records, also when the photo stage failed."""
    store, credit = folder / "fotos", {}
    for record in records:
        fine = []
        for url in record.get("photos", []):
            if url.startswith(BASE):
                name = url.removeprefix(BASE)
                street = re.fullmatch(r"mapillary-(\d+)\.jpg", name)
                if not street or not (store / name).exists():
                    continue
                author = record.get("photo_authors", {}).get(url) or "autor não informado"
                credit[name] = f"{name}: {author}, https://www.mapillary.com/app/?pKey={street[1]}, CC BY-SA 4.0, reduzida"
            fine.append(url)
        if len(fine) < len(record.get("photos", [])):
            _set(record, fine)
            if "photo" in record:
                record["photo"] = stage(record)
    for name in credit:
        _write(Path(out) / "fotos" / name, (store / name).read_bytes())
    if credit:
        lines = ["Licença: https://creativecommons.org/licenses/by-sa/4.0/", *sorted(credit.values())]
        _write(Path(out) / "fotos" / "CREDITOS.txt", ("\n".join(lines) + "\n").encode())
    return len(credit)
