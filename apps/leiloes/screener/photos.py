"""The pictures of each property (docs/photos.md). The ad's own come first; when it has none, another ad's.

1. the ad's own photos, checked to load and to be a picture ("anuncio", said by leaving the photo out of photo_sources);
3. the same property in another ad, open or finished ("outro_site"), then another unit's ad in the same building ("predio");
5. an aerial view of the geocoded address ("aerea"): the page draws it from the record's "geo", so there is no link here.

Stage 6 (Mapillary's street photos, for every property with a position) is in street.py. Stage 2, pictures inside editais, was tested and left out (docs/photos.md). Each record gets "photo", the stage of its first picture.
What was checked is kept between runs in verdicts.json: only hashes, dates and verdicts, never a picture.
"""
import hashlib
import io
import os
import threading
import time
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image, ImageStat

from . import streets
from .dedupe import Item, _same_address_unit, _same_street, hard_conflict, item, link
from .geocode import INDEX, PRECISE, _load, _save
from .http import Blocked, Missing
from .models import Listing

SECONDS = 1500  # env LEILOES_PHOTO_SECONDS
GRACE = 60  # for a request under way when the time is up
RECHECK_DAYS = {"ok": 30, "dead": 3, "bad": 30}
MIN_WIDTH, MIN_HEIGHT = 120, 120  # some sites publish only a thumbnail, which still shows the property
MAX_SHAPE = 4.0  # wider or taller than this is a banner
REPEATS = 3  # one file under this many different buildings is a placeholder
UNREAD = {"armazupleilaovipprd-uploads-publico.leilaovip.com.br"}  # refused us once; its links are kept unchecked
CAIXA = "venda-imoveis.caixa.gov.br"

Image.MAX_IMAGE_PIXELS = 60_000_000


def key(url: str) -> str:
    return hashlib.sha256(url.encode()).hexdigest()[:20]


# ---------------------------------------------------------------- stage 1: does the picture load?

def judge(data: bytes) -> str:
    """"ok", or "bad" for a file that is no picture of a property: too small, a banner, or one flat colour."""
    try:
        with Image.open(io.BytesIO(data)) as image:
            width, height = image.size
            if width < MIN_WIDTH or height < MIN_HEIGHT or max(width / height, height / width) > MAX_SHAPE:
                return "bad"
            image.draft("RGB", (320, 320))
            small = image.convert("RGB")
            small.thumbnail((160, 160))
            return "bad" if max(ImageStat.Stat(small).stddev) < 6 else "ok"
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        return "bad"


def _wait(verdict: str, name: str) -> float:
    """Seconds a verdict holds, spread so that a day's checks do not all come due together."""
    return RECHECK_DAYS[verdict] * 86400 * (0.75 + int(name[:4], 16) / 0x20000)


class Checker:
    def __init__(self, client, path: Path, deadline: float):
        self.client, self.path, self.deadline = client, Path(path), deadline
        self.known, self.now = _load(self.path), time.time()
        self.refused = set(UNREAD)
        self.tally: Counter = Counter()
        self.placeholders: set[str] = set()

    def verdict(self, url: str) -> str:
        """What is known of the link, an expired verdict included; "" when it was never checked."""
        return self.known.get(key(url), [""])[0]

    def due(self, url: str) -> bool:
        entry = self.known.get(key(url))
        return urlsplit(url).netloc not in self.refused and (
            not entry or self.now - entry[1] > _wait(entry[0], key(url)))

    def _check(self, url: str) -> None:
        try:
            data = self.client.picture(url)
            self.known[key(url)] = [judge(data), int(self.now), hashlib.sha256(data).hexdigest()[:16]]
        except Missing:
            self.known[key(url)] = ["dead", int(self.now), ""]
        except Blocked:
            self.refused.add(urlsplit(url).netloc)
            self.tally["recusado"] += 1
            return
        except Exception:  # a slow or failing server proves nothing about the picture
            self.tally["sem resposta"] += 1
            return
        self.tally[self.known[key(url)][0]] += 1

    def _host(self, urls: list[str]) -> None:
        misses = 0
        for url in urls:
            if time.monotonic() > self.deadline or urlsplit(url).netloc in self.refused or misses >= 5:
                return
            before = self.tally["sem resposta"]
            self._check(url)
            misses = misses + 1 if self.tally["sem resposta"] > before else 0

    def run(self, urls: list[str]) -> None:
        """Check the links that are due, the hosts side by side and each at its own pace."""
        hosts = defaultdict(list)
        for url in dict.fromkeys(urls):
            if self.due(url):
                hosts[urlsplit(url).netloc].append(url)
        # Not a pool: its threads would keep the program alive, and one stuck host must not hold up the rest.
        threads = [threading.Thread(target=self._host, args=(urls,), daemon=True) for urls in hosts.values()]
        for t in threads:
            t.start()
        for t in threads:
            t.join(max(0.0, self.deadline + GRACE - time.monotonic()))
        self.save()

    def save(self) -> None:
        _save(self.path, dict(self.known))

    def usable(self, url: str) -> bool:
        """Nothing is known against the link."""
        verdict, _, digest = self.known.get(key(url), ["", 0, ""])
        return verdict not in ("dead", "bad") and digest not in self.placeholders

    def forget(self, urls: set[str]) -> None:
        kept = {key(u) for u in urls}
        self.known = {k: v for k, v in self.known.items() if k in kept or self.now - v[1] < 90 * 86400}


def check_ads(records: list[dict], checker: Checker) -> None:
    """Drop links that do not load or are no picture. Only the first good one of each ad needs checking:
    the page itself skips a later one that fails."""
    waiting = sorted((r for r in records if r.get("photos")), key=lambda r: (
        checker.verdict(r["photos"][0]) != "", urlsplit(r["photos"][0]).netloc == CAIXA, r.get("first_seen", "")))
    for _ in range(8):  # an ad has at most 6 photos
        first = {id(r): next((u for u in r["photos"] if checker.verdict(u) not in ("dead", "bad")
                              or checker.due(u)), "") for r in waiting}
        due = [u for r in waiting if (u := first[id(r)]) and checker.due(u)]
        if not due or time.monotonic() > checker.deadline:
            break
        checker.run(due)
        waiting = [r for r in waiting if checker.verdict(first[id(r)]) in ("dead", "bad")]
    checker.placeholders = _placeholders(records, checker)
    for record in records:
        if record.get("photos"):
            _set(record, [u for u in record["photos"] if checker.usable(u)])


def _placeholders(records: list[dict], checker: Checker) -> set[str]:
    """Files that turn up under several buildings: a "no photo" image or a logo. Rooms of one building share theirs."""
    seen = defaultdict(set)
    for r in records:
        for url in r.get("photos", []):
            if digest := checker.known.get(key(url), ["", 0, ""])[2]:
                street, number = streets.of_address(r.get("address", "")), streets.number_of(r.get("address", ""))
                seen[digest].add((r.get("city"), street, number) if street and number else r["id"])
    return {digest for digest, places in seen.items() if len(places) >= REPEATS}


def _set(record: dict, photos: list[str]) -> None:
    """Write the photos, and drop what is said about photos that are gone."""
    for name, kept in (("photos", photos),
                       ("photos_illustrative", [u for u in record.get("photos_illustrative", []) if u in photos]),
                       ("photo_sources", {u: s for u, s in record.get("photo_sources", {}).items() if u in photos}),
                       ("photo_dates", {u: s for u, s in record.get("photo_dates", {}).items() if u in photos}),
                       ("photo_authors", {u: s for u, s in record.get("photo_authors", {}).items() if u in photos})):
        if kept:
            record[name] = kept
        else:
            record.pop(name, None)


# ---------------------------------------------------------------- stage 3: the same property, the same building

def _item(record: dict) -> Item:
    source = record["sources"][0]
    x = Listing(source["name"], source["url"], "", **{k: record[k] for k in (
        "address", "complement", "city", "neighbourhood", "matricula", "cartorio", "case_number", "kind",
        "area_private", "area_total", "area_land") if k in record})
    numbers = {s["url"].partition("hdnimovel=")[2].lstrip("0") for s in record["sources"]} - {""}
    x.bank_ref = numbers.pop() if len(numbers) == 1 else ""
    return item(x)


def _own(record: dict) -> list[str]:
    """The ad's own photos that may show the property."""
    other = record.get("photo_sources", {})
    return [u for u in record.get("photos", []) if u not in other and u not in record.get("photos_illustrative", [])]


def same_property(a: Item, b: Item) -> bool:
    if not a.city or a.city != b.city or hard_conflict(a, b):
        return False
    if a.matricula and a.matricula == b.matricula and not (a.office and b.office and a.office != b.office):
        # Numbers repeat between offices, and one parent number covers lots on several streets (as in dedupe.match).
        streets_clash = a.street and b.street and not _same_street(a, b)
        doors_clash = a.number and b.number and a.number != b.number
        if not (streets_clash or doors_clash) or (streets_clash and a.office and a.office == b.office):
            return True
    return bool(a.unit_known and b.unit_known and _same_address_unit(a, b))


def same_building(a: Item, b: Item) -> bool:
    return bool(a.city and a.city == b.city and a.number and a.number == b.number and _same_street(a, b)
                and (not a.x.neighbourhood or not b.x.neighbourhood or a.x.neighbourhood == b.x.neighbourhood))


def borrow(records: list[dict], past: list[dict], checker: Checker) -> None:
    """Fill records without a photo from other ads."""
    bare = [r for r in records if not r.get("photos")]
    if not bare:
        return
    donors = [(r, _item(r)) for r in (*records, *past) if r.get("sources") and _own(r)]
    for record in bare:
        me = _item(record)
        twins = [(u, "outro_site") for r, other in donors if same_property(me, other) for u in _own(r)]
        # Another unit's own photos show its rooms. Caixa's one photo shows the building from the street.
        flats = [(u, "predio") for r, other in donors if record.get("kind") == r.get("kind") == "apartamento"
                 and same_building(me, other) for u in _own(r) if urlsplit(u).netloc == CAIXA]
        for found in (twins, flats[:3]):
            checker.run([u for u, _ in found[:6]])
            found = [(u, s) for u, s in found if checker.usable(u)]
            if found:
                chosen = dict(found[:6] if found[0][1] == "outro_site" else found[:1])
                record["photos"], record["photo_sources"] = list(chosen), chosen
                break


# ---------------------------------------------------------------- the run

STAGES = ("anuncio", "ilustrativa", "edital", "outro_site", "predio", "rua", "rua_proxima", "aerea", "nenhuma")


def stage(record: dict) -> str:
    """Where the first picture the page shows comes from."""
    if photos := record.get("photos"):
        if photos[0] in (record.get("photos_illustrative") or []):
            return "ilustrativa"
        return (record.get("photo_sources") or {}).get(photos[0], "anuncio")
    return "aerea" if (record.get("geo") or {}).get("precision") in PRECISE else "nenhuma"


def pictures_of(records: list[dict]) -> dict:
    """How many records have no picture, one, or two and more, the aerial view included."""
    count = Counter(min(2, len(r.get("photos", [])) + ((r.get("geo") or {}).get("precision") in PRECISE)) for r in records)
    return {"0": count[0], "1": count[1], "2+": count[2]}


def limit(folder: Path) -> float:
    return float(os.getenv("LEILOES_PHOTO_SECONDS") or SECONDS)


def _stage(name: str, call) -> None:
    """One stage failing leaves the others their turn."""
    try:
        call()
    except Exception as e:
        print(f"photos: {name}: {type(e).__name__}", flush=True)


def attach(records: list[dict], past: list[dict], client, folder: Path, seconds: float | None = None) -> dict:
    """Fill photos, photo_sources and photo. Returns the counts for cobertura.json."""
    from . import street  # it builds on this module
    checker = Checker(client, Path(folder) / "verdicts.json", time.monotonic() + (limit(folder) if seconds is None else seconds))
    for record in (*records, *past):  # a kept record brings what an earlier run lent it; that is worked out again
        lent = record.get("photo_sources", {})
        _set(record, [u for u in record.get("photos", []) if u not in lent and link(u)])
        record.pop("photo", None)
    checker.forget({u for r in (*records, *past) for u in r.get("photos", [])})
    check_ads(records, checker)
    files, token = Path(folder), os.getenv("MAPILLARY_TOKEN", "").strip()
    borrow(records, past, checker)
    streets_found: dict = {}
    if token:  # after the ad's photos, for every property with a position
        _stage("rua", lambda: streets_found.update(street.from_the_street(
            records, client, files, checker.deadline, token, files.parent / "geo" / "cnefe" / INDEX)))
    for record in records:
        record["photo"] = stage(record)
        (record.get("geo") or {}).pop("door", None)  # only for the street stage
    checker.save()
    counts = Counter(r["photo"] for r in records)
    first = [r["photos"][0] for r in records if r.get("photos")]
    report = {"stages": {s: counts[s] for s in STAGES if counts[s]},
              "verified": sum(checker.verdict(u) == "ok" for u in first), "links": len(first),
              "geo": dict(Counter(r.get("geo", {}).get("precision", "sem") for r in records)),
              "street": streets_found, "pictures": pictures_of(records), "checked": dict(checker.tally)}
    print(f"photos: {report}", flush=True)
    return report
