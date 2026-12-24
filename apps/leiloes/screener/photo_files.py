"""Stages 2 and 6: pictures that need a copy of our own, because their source has no lasting public link to them.

Stage 2, "edital": the photos inside a notice or appraisal report. These files name people, and many are scans, so a
picture goes through two gates. The filters here drop scanned pages, text, logos and maps. What is left is only a
candidate: it is published when a person has looked at it, made sure that it shows this lot, and put its fingerprint and the address of
the notice in data/fotos-aprovadas.json. Taking it out of that file takes the picture down.
`python -m screener.photo_files URL FOLDER` writes a document's candidates to a folder for that check.

Stage 6, "rua": Mapillary's street photos (CC BY-SA 4.0, faces and plates blurred by them), only with MAPILLARY_TOKEN.
Its links expire, so the picture is copied.

Copies carry no metadata. They live in the cache and go to the branch leiloes-data as fotos/<fingerprint>.jpg.
"""
import hashlib
import io
import json
import math
import re
import sys
import tempfile
import time
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image

from . import documents
from .geocode import _load, _save, metres
from .http import Blocked, Missing, Unfit
from .photos import UNREAD, _set, judge, key, stage

BASE = "https://jplepecki.tech/data/leiloes/fotos/"
APPROVED = Path(__file__).parents[1] / "data" / "fotos-aprovadas.json"
MAX_SIDE = 1200
MIN_WIDTH, MIN_HEIGHT = 400, 300
MAX_PIXELS = 60_000_000
PAGE_SHARE = 0.6  # pictures covering more of a page than this are the page itself, scanned
MAX_WORDS = 2  # readable words a photo may hold
READ_DAYS = 30
SECONDS = 600  # this stage's share of the time, so that the stages after it get theirs
SPARE = 240  # what one document may still take when the time is up
FILE_SECONDS = 90  # for one download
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


def fingerprint(data: bytes) -> str:
    """Of the pixels as they come out of the document, so that it does not change with our JPEG settings."""
    with Image.open(io.BytesIO(data)) as image:
        return hashlib.sha256(repr(image.size).encode() + image.convert("RGB").tobytes()).hexdigest()[:24]


# ---------------------------------------------------------------- stage 2: inside a document

def listed(table: str) -> list[dict]:
    """The rows of `pdfimages -list`."""
    rows = []
    for line in table.splitlines()[2:]:
        c = line.split()
        if len(c) >= 14 and c[0].isdigit():
            rows.append({"page": int(c[0]), "num": int(c[1]), "type": c[2], "width": int(c[3]), "height": int(c[4]),
                         "parts": int(c[6]), "object": c[10], "x_ppi": float(c[12]) or 1, "y_ppi": float(c[13]) or 1})
    return rows


def promising(rows: list[dict], page_area: float) -> list[dict]:
    """Pictures of a photo's size and shape, on pages that are not scans. page_area in square inches."""
    share: dict[int, float] = {}
    pages: dict[str, set] = {}
    for r in rows:
        if r["type"] == "image":
            r["share"] = r["width"] / r["x_ppi"] * r["height"] / r["y_ppi"] / page_area
            share[r["page"]] = share.get(r["page"], 0) + r["share"]
            pages.setdefault(r["object"], set()).add(r["page"])
    return [r for r in rows if r["type"] == "image" and r["parts"] >= 3
            and r["width"] >= MIN_WIDTH and r["height"] >= MIN_HEIGHT and r["width"] * r["height"] <= MAX_PIXELS
            and 0.5 <= r["width"] / r["height"] <= 2.4
            and r["share"] <= PAGE_SHARE and (share[r["page"]] <= PAGE_SHARE or not _strips(rows, r["page"]))
            and len(pages[r["object"]]) == 1]  # on several pages: a letterhead


def _strips(rows: list[dict], page: int) -> bool:
    """The page is cut into bands, as some scanners do."""
    return any(r["page"] == page and r["type"] == "image" and r["width"] > 5 * r["height"] for r in rows)


def like_a_photo(image: Image.Image) -> bool:
    """Many colours and little blank paper; a logo, a form, a plan or a street map has few or is mostly white."""
    small = image.convert("RGB").resize((64, 64))
    pixels = list(small.getdata())
    paper = sum(min(p) > 235 for p in pixels) / len(pixels)
    tones = len({(r >> 4, g >> 4, b >> 4) for r, g, b in pixels})
    colour = sum(max(p) - min(p) > 12 for p in pixels) / len(pixels)
    return paper < 0.35 and tones >= 90 and colour > 0.15


def words_in(path: Path) -> int:
    """Readable words, seen at twice the size so that small print counts too."""
    with Image.open(path) as image:
        big = image.convert("L")
        scale = max(1.0, min(3.0, 2400 / max(big.size)))
        big = big.resize((int(big.width * scale), int(big.height * scale)))
        copy = path.with_suffix(".ocr.png")
        big.save(copy)
    seen = 0
    for layout in ("11", "6"):  # scattered words, then a block of text
        table = documents._run(["tesseract", str(copy), "-", "-l", "por", "--psm", layout, "tsv"], 90)
        count = 0
        for line in table.splitlines()[1:]:
            c = line.split("\t")
            if len(c) == 12 and float(c[10]) >= 60 and re.search(r"[^\W\d_]{3,}|\d{3,}", c[11]):
                count += 1
        seen = max(seen, count)
    copy.unlink()
    return seen


def candidates(data: bytes, deadline: float = math.inf) -> list[tuple[str, bytes]]:
    """[(fingerprint, clean JPEG)] of the pictures in a PDF that may be photos of a property.
    TimeoutError after the deadline: half a file is not an answer."""
    if not documents.have("pdfimages", "pdfinfo", "tesseract"):
        raise documents.Deferred("poppler or tesseract is not installed")
    with tempfile.TemporaryDirectory(prefix="leiloes-fotos-") as tmp:
        pdf = Path(tmp) / "doc.pdf"
        pdf.write_bytes(data)
        size = re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", documents._run(["pdfinfo", str(pdf)], 30))
        area = float(size[1]) * float(size[2]) / 72 ** 2 if size else 93.0
        rows = listed(documents._run(["pdfimages", "-list", "-l", str(documents.MAX_PAGES), str(pdf)], 60))
        found = []
        for r in promising(rows, area)[:20]:
            if time.monotonic() > deadline:
                raise TimeoutError
            page = str(r["page"])
            stem = Path(tmp) / f"p{page}"
            if not list(Path(tmp).glob(f"p{page}-*.png")):
                documents._run(["pdfimages", "-png", "-f", page, "-l", page, str(pdf), str(stem)], 120)
            first = min(x["num"] for x in rows if x["page"] == r["page"])
            files = sorted(Path(tmp).glob(f"p{page}-*.png"))
            if r["num"] - first >= len(files):
                continue
            file = files[r["num"] - first]
            with Image.open(file) as image:
                if image.size != (r["width"], r["height"]) or not like_a_photo(image):
                    continue
                name, copy = fingerprint(file.read_bytes()), clean(image)
            if judge(copy) == "ok" and words_in(file) <= MAX_WORDS:
                found.append((name, copy))
        return list(dict(found).items())


def approved() -> dict[str, str]:
    """{fingerprint: address of the notice it was approved for}"""
    fotos = _load(APPROVED).get("fotos")
    return fotos if isinstance(fotos, dict) else {}


def from_documents(records: list[dict], past: list[dict], client, folder: Path, deadline: float) -> None:
    """Fill records without a photo from their edital."""
    deadline = min(deadline - SPARE, time.monotonic() + SECONDS)
    known, now, approvals = _load(folder / "documentos.json"), time.time(), approved()
    shared: dict[str, int] = {}
    for r in (*records, *past):
        shared[r.get("edital_url", "")] = shared.get(r.get("edital_url", ""), 0) + 1
    refused: set[str] = set()
    tools = True
    try:
        for record in records:
            url = record.get("edital_url", "")
            host = urlsplit(url).netloc
            # A notice of several lots holds other lots' photos too.
            if record.get("photos") or not host or shared[url] > 1 or host in UNREAD:
                continue
            fine = {n for n, notice in approvals.items() if notice == url}
            entry = known.get(key(url))
            missing = entry and any(n in fine and not (folder / "fotos" / f"{n}.jpg").exists() for n in entry[1])
            if (tools and host not in refused and time.monotonic() < deadline
                    and (not entry or missing or now - entry[0] > READ_DAYS * 86400)):
                try:
                    found = _read(client, url, deadline)
                except documents.Deferred as e:
                    print(f"photo_files: {e}", flush=True)
                    tools = False
                except Blocked:  # says nothing about the document, and the rest of the site is left alone
                    refused.add(host)
                except Exception as e:  # a slow server or a broken file: next run
                    print(f"photo_files: {type(e).__name__}", flush=True)
                else:
                    if not found and entry and fine & set(entry[1]):  # a page of maintenance, not a new notice
                        found = [(n, b"") for n in entry[1]]
                    for name, copy in found:
                        if name in fine and copy:
                            _write(folder / "fotos" / f"{name}.jpg", copy)
                    entry = known[key(url)] = [int(now), [n for n, _ in found]]
            names = entry[1] if entry else []  # after a failure, what an earlier run found still holds
            ready = [f"{BASE}{n}.jpg" for n in names if n in fine and (folder / "fotos" / f"{n}.jpg").exists()][:6]
            if ready:
                record["photos"], record["photo_sources"] = ready, {u: "edital" for u in ready}
            for n in names:
                if n not in fine:
                    print(f"photo_files: candidata {n} no edital de {record['id']}, à espera de aprovação", flush=True)
    finally:
        _save(folder / "documentos.json", known)


def _read(client, url: str, deadline: float) -> list[tuple[str, bytes]]:
    try:
        data = client.picture(url, FILE_SECONDS, documents.MAX_BYTES)
        return candidates(data, deadline) if data[:1024].lstrip().startswith(b"%PDF") else []
    except (Missing, Unfit, documents.Unreadable, Image.DecompressionBombError):
        return []


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_bytes(data)
    temp.replace(path)


# ---------------------------------------------------------------- stage 6: the street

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
                    print(f"photo_files: {e}", flush=True)
                    asking = False
                except Exception as e:  # one door that fails leaves the others their turn
                    print(f"photo_files: Mapillary: {type(e).__name__}", flush=True)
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


# ---------------------------------------------------------------- the run

def publish(records: list[dict], folder: Path, out: Path) -> int:
    """Copy the pictures the records point at to the output, and nothing else. Runs even when the photo stage failed:
    a picture whose approval was withdrawn is deleted, and links to pictures there are no more leave the records."""
    approvals, store = approved(), folder / "fotos"
    for file in store.glob("*") if store.is_dir() else ():
        if not (file.stem in approvals or file.stem.startswith("mapillary-")) or file.suffix != ".jpg":
            file.unlink()
    credit: dict[str, str] = {}
    for record in records:
        fine = []
        for url in record.get("photos", []):
            name = url.removeprefix(BASE)
            if url.startswith(BASE):
                stem = name.removesuffix(".jpg")
                street = re.fullmatch(r"mapillary-(\d+)", stem)
                if not (re.fullmatch(r"[\w-]+\.jpg", name) and (store / name).exists()
                        and (street or approvals.get(stem) == record.get("edital_url"))):
                    continue
                author = record.get("photo_authors", {}).get(url) or "autor não informado"
                credit[name] = (f"{name}: {author}, https://www.mapillary.com/app/?pKey={street[1]}, CC BY-SA 4.0, reduzida"
                                if street else f"{name}: do edital {record['edital_url']}")
            fine.append(url)
        if len(fine) < len(record.get("photos", [])):
            _set(record, fine)
            if "photo" in record:
                record["photo"] = stage(record)
    for name in credit:
        _write(Path(out) / "fotos" / name, (store / name).read_bytes())
    if credit:
        lines = ["Licença das fotos do Mapillary: https://creativecommons.org/licenses/by-sa/4.0/", *sorted(credit.values())]
        _write(Path(out) / "fotos" / "CREDITOS.txt", ("\n".join(lines) + "\n").encode())
    return len(credit)


def main(argv: list[str]) -> int:
    from .http import Client
    url, folder = argv
    with tempfile.TemporaryDirectory() as tmp:
        for name, copy in candidates(Client(tmp).picture(url, FILE_SECONDS, documents.MAX_BYTES)):
            _write(Path(folder) / f"{name}.jpg", copy)
            print(name)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
