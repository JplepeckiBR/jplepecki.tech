"""Stage 6, "rua": Mapillary's street photos (CC BY-SA 4.0, faces and plates blurred by them), only with MAPILLARY_TOKEN.

Its links expire, so the picture is copied, without its metadata. The copies live in the cache and go to the branch
leiloes-data as fotos/mapillary-<id>.jpg, with fotos/CREDITOS.txt.
"""
import io
import json
import math
import re
import time
from pathlib import Path

from PIL import Image

from .geocode import _load, _save, metres
from .http import Blocked
from .photos import _set, judge, stage

BASE = "https://jplepecki.tech/data/leiloes/fotos/"
MAX_SIDE = 1200
MAPILLARY = "https://graph.mapillary.com/images"
STREET_REACH = 40  # metres from the door to the camera


def clean(image: Image.Image) -> bytes:
    """A smaller JPEG with nothing but the pixels."""
    plain = Image.new("RGB", image.size, "white")
    plain.paste(image.convert("RGB"))
    plain.thumbnail((MAX_SIDE, MAX_SIDE))
    out = io.BytesIO()
    plain.save(out, "JPEG", quality=82, optimize=True)
    return out.getvalue()


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_bytes(data)
    temp.replace(path)


def facing(camera: tuple[float, float], angle: float, door: tuple[float, float]) -> bool:
    """The camera looks towards the door."""
    north, east = door[0] - camera[0], (door[1] - camera[1]) * math.cos(math.radians(door[0]))
    bearing = math.degrees(math.atan2(east, north)) % 360
    return abs((bearing - angle + 180) % 360 - 180) <= 45


def pick(images: list[dict], door: tuple[float, float]) -> dict | None:
    """The newest flat picture that faces the door from close by."""
    good = []
    for i in images:
        spot = (i.get("computed_geometry") or i.get("geometry") or {}).get("coordinates")
        angle = i.get("computed_compass_angle", i.get("compass_angle"))
        if not spot or angle is None or i.get("is_pano") or not i.get("thumb_1024_url"):
            continue
        camera = (spot[1], spot[0])
        if 4 <= metres(camera, door) <= STREET_REACH and facing(camera, angle, door):
            good.append(i)
    return max(good, key=lambda i: i.get("captured_at", 0), default=None)


def from_the_street(records: list[dict], client, folder: Path, deadline: float, token: str) -> None:
    """Fill records without a photo whose position is the very door."""
    known, now, asking = _load(folder / "mapillary.json"), time.time(), True
    try:
        for record in records:
            geo = record.get("geo", {})
            if record.get("photos") or geo.get("precision") != "numero" or record.get("kind") == "terreno":
                continue
            door = geo["lat"], geo["lon"]
            place = f"{door[0]:.6f},{door[1]:.6f}"
            entry = known.get(place)  # [file name, when, author]
            stale = not entry or now - entry[1] > 90 * 86400 or (
                entry[0] and not (folder / "fotos" / f"{entry[0]}.jpg").exists())
            if stale and asking and time.monotonic() < deadline:
                try:
                    name, author = _street_photo(client, folder, door, token)
                    entry = known[place] = [name, int(now), author]
                except Blocked as e:
                    print(f"street: {e}", flush=True)
                    asking = False
                except Exception as e:  # one door that fails leaves the others their turn
                    print(f"street: {type(e).__name__}", flush=True)
                time.sleep(0.5)
            if entry and entry[0] and (folder / "fotos" / f"{entry[0]}.jpg").exists():
                url = f"{BASE}{entry[0]}.jpg"
                record["photos"], record["photo_sources"] = [url], {url: "rua"}
                if entry[2]:
                    record["photo_authors"] = {url: entry[2]}
    finally:
        _save(folder / "mapillary.json", known)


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


def _street_photo(client, folder: Path, door: tuple[float, float], token: str) -> tuple[str, str]:
    """(file name, author), both empty when nothing shows the door."""
    dy = STREET_REACH / 111_320
    dx = dy / math.cos(math.radians(door[0]))
    answer = _answer(client, MAPILLARY, headers={"Authorization": f"OAuth {token}"}, params={
        "bbox": f"{door[1] - dx:.6f},{door[0] - dy:.6f},{door[1] + dx:.6f},{door[0] + dy:.6f}", "limit": 100,
        "fields": "id,computed_geometry,geometry,computed_compass_angle,compass_angle,captured_at,is_pano,"
                  "thumb_1024_url,creator"})
    best = pick(json.loads(answer).get("data", []), door)
    if not best:
        return "", ""
    picture = _answer(client, best["thumb_1024_url"])
    if judge(picture) != "ok":
        return "", ""
    name = f"mapillary-{re.sub(r'[^0-9]', '', str(best['id']))}"
    with Image.open(io.BytesIO(picture)) as image:
        _write(folder / "fotos" / f"{name}.jpg", clean(image))
    return name, str((best.get("creator") or {}).get("username") or "")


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
