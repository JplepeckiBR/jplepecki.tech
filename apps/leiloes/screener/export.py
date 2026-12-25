"""Write leiloes.json, leiloes-passados.json and cobertura.json (docs/data-contract.md, docs/pipeline.md).

There is no database: the files of the previous run are the state. They give each property a stable id and
first_seen date, keep finished listings, and stand in for a source that fails today. No description text is
ever written.
"""
import hashlib
import json
import logging
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import documents, fields, geo
from .dedupe import leftovers, over, phase_price, price_of

log = logging.getLogger(__name__)

OPEN, PAST, COVERAGE = "leiloes.json", "leiloes-passados.json", "cobertura.json"
PAST_DAYS, PAST_MAX = 120, 3000  # finished listings kept
KEEP_DAYS = 14  # how long a failing source's old listings stand in for it
KEPT_DAYS = 30  # how long a value outlives the last reading of the document it came from
UNDATED_DAYS = 45  # an auction that never states a date is taken to have happened by then
HISTORY = 60
COLLAPSE = 0.4  # fewer lots than this share of the last run means the scraper broke

FILL = {
    "area": lambda r: any(r.get(k) for k in ("area_private", "area_total", "area_land")),
    "kind": lambda r: r.get("kind", "outro") != "outro",
    "price": lambda r: bool(r.get("price")),
    "dates": lambda r: any(x.get("date") for x in r.get("rounds", [])),
    "occupancy": lambda r: "occupancy" in r,
    "bedrooms": lambda r: "bedrooms" in r,
    **{k: lambda r, k=k: k in r for k in ("suites", "bathrooms", "parking", "floor", "condo_fee", "iptu", "built")},
    "neighbourhood": lambda r: "neighbourhood" in r,
    "photo": lambda r: bool(r.get("photos")),
}


def read(folder: Path, name: str) -> dict:
    try:
        data = json.loads((Path(folder) / name).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def judge(status: dict[str, dict], before: dict, today: str) -> None:
    """A source that suddenly returns nothing, or a fraction of what it did, has failed. Sets ok and note."""
    known = {s["name"]: s for s in before.get("sources", [])}
    for name, s in status.items():
        old = known.get(name, {})
        if s["ok"] and not s["count"] and old.get("last_ok_count"):
            s["ok"], s["note"] = False, f"nenhum lote hoje; antes eram {old['last_ok_count']}"
        elif s["ok"] and old.get("count", 0) >= 10 and s["count"] < COLLAPSE * old["count"]:
            s["ok"], s["note"] = False, f"só {s['count']} lotes hoje; antes eram {old['count']}"
        s["last_ok"] = today if s["ok"] else old.get("last_ok", "")
        s["last_ok_count"] = s["count"] if s["ok"] else old.get("last_ok_count", 0)


def _names(record: dict) -> set[str]:
    return {s["name"] for s in record.get("sources", [])}


def _keys(record: dict, shared: set[str]) -> list[str]:
    """What identifies a property between runs. A URL that serves several lots needs the address too."""
    where = f"{record.get('address', '')}|{record.get('complement', '')}".lower()
    keys = [f"{s['url']}|{where}" if s["url"] in shared else s["url"] for s in record.get("sources", [])]
    if record.get("matricula"):
        keys.append(f"mat|{record.get('city', '')}|{record.get('cartorio', '')}|{record['matricula']}|"
                    f"{record.get('complement', '')}")
    return keys


def _shared_urls(*collections: list[dict]) -> set[str]:
    shared = set()
    for records in collections:
        seen = Counter(u for r in records for u in {s["url"] for s in r.get("sources", [])})
        shared |= {u for u, n in seen.items() if n > 1}
    return shared


def _new_id(record: dict, shared: set[str], taken: set[str]) -> str:
    seed = next(iter(_keys(record, shared)), json.dumps(record, sort_keys=True))
    n = 0
    while (new := hashlib.sha256(f"{seed}|{n}".encode()).hexdigest()[:12]) in taken:
        n += 1
    return new


def identify(records: list[dict], previous: list[dict], today: str) -> dict[str, dict]:
    """Give each record the id and first_seen it had. Returns {id: previous record} for those found."""
    shared = _shared_urls(records, previous)
    index = {}
    for old in previous:
        for key in _keys(old, shared):
            index.setdefault(key, []).append(old)
    # A record still open keeps its id before any finished one; among equals, the older one.
    standing = {old["id"]: ("ended" in old, old.get("first_seen", today)) for old in previous}
    scores = []
    for i, record in enumerate(records):
        hits = Counter(old["id"] for key in _keys(record, shared) for old in index.get(key, []))
        # Where two earlier records are now one, that is the id people are most likely to have saved.
        scores += [(standing[old_id], -n, i, old_id) for old_id, n in hits.items()]
    by_id = {old["id"]: old for old in previous}
    found, taken, done = {}, set(by_id), set()
    for _, _, i, old_id in sorted(scores):
        if i not in done and old_id not in found:
            done.add(i)
            old = by_id[old_id]
            records[i]["id"] = old_id
            records[i]["first_seen"] = old.get("first_seen", today)
            found[old_id] = old
    for i, record in enumerate(records):
        if i not in done:
            record["id"] = _new_id(record, shared, taken)
            record["first_seen"] = today
            taken.add(record["id"])
    return found


def _still_on(record: dict, now: str) -> bool:
    dates = [r["date"] for r in record.get("rounds", []) if r.get("date")]
    return not dates or any(not over(d, now) for d in dates)


# Boards that keep old notices up after the auction.
NOTICES = {"Sindicato dos Leiloeiros RJ"}


def _stale(record: dict, today: str, listed: bool = False) -> bool:
    """Undated for too long. A lot still on its seller's own site is open; an old notice proves nothing."""
    if listed and any(s["name"] not in NOTICES for s in record.get("sources", [])):
        return False
    if record.get("sale") != "leilao" or any(r.get("date") for r in record.get("rounds", [])):
        return False
    return record.get("first_seen", today) < (date.fromisoformat(today) - timedelta(days=UNDATED_DAYS)).isoformat()


def _restore_rounds(record: dict, lost: list[dict], now: str) -> None:
    """A bank's list has no dates, so an auctioneer that failed today still knows the rounds best."""
    if any(r.get("date") for r in record.get("rounds", [])):
        return
    # What the sources that answered today ask for the first round.
    asked = {s["price_1"] for s in record["sources"] if s not in lost and s.get("price_1")}
    for s in lost:
        rounds = [{"n": n, "date": s[f"date_{n}"]} | ({"min": s[f"price_{n}"]} if s.get(f"price_{n}") else {})
                  for n in (1, 2) if s.get(f"date_{n}")]
        if not rounds or all(over(r["date"], now) for r in rounds):
            continue
        # Some auctioneers round to the real where the bank's list has cents.
        if asked and s.get("price_1") and all(abs(s["price_1"] - p) > 1 for p in asked):
            continue  # the price changed since, so this may be another auction
        record["rounds"] = rounds
        return


def _reprice(record: dict, now: str) -> None:
    if record.get("rounds"):
        rounds = record["rounds"]
        price, n = price_of(rounds, now)
        if record.get("sale") == "venda_direta":
            price, n = phase_price(rounds, now) or (price, n)
        if price:
            record["price"], record["price_round"] = price, n


_DOCUMENT = {"edital": "edital_url", "matricula": "registry_url"}


def _keep_unread(record: dict, old: dict, unread: set[tuple[str, str]], last: str, today: str, outdated: bool) -> None:
    """A document that could not be read today says nothing new: keep what it said before, if it is still the
    same file, this run got nothing for the field and it was read not too long ago. `kept` records when."""
    # The link first: the day of a copy is only kept beside the same link.
    for name, origin in sorted(old.get("origin", {}).items(), key=lambda kv: kv[0] != "registry_url"):
        if name == "registry_issued" and record.get("registry_url") != old.get("registry_url"):
            continue
        if outdated and name == "debts":
            continue  # read under other rules, which may have said the opposite: who pays is never guessed
        link = _DOCUMENT.get(origin)
        url = link and old.get(link)
        if not url or record.get(link) != url or not any((url, s["url"]) in unread for s in record["sources"]):
            continue
        read_on = old.get("kept", {}).get(origin) or last
        if read_on < (date.fromisoformat(today) - timedelta(days=KEPT_DAYS)).isoformat():
            continue
        if name == "debts" or name.startswith("debt_"):
            key = name.removeprefix("debt_")
            gone = {k: v for k, v in old.get("debts", {}).items()
                    if (name == "debts" or k == key) and k not in record.get("debts", {})}
            if not gone:
                continue
            record["debts"] = record.get("debts", {}) | gone
        elif name in old and name not in record:
            record[name] = old[name]
        else:
            continue
        record["origin"] = record.get("origin", {}) | {name: origin}
        record["kept"] = record.get("kept", {}) | {origin: read_on}


def _ended(record: dict, today: str) -> str:
    dates = [r["date"][:10] for r in record.get("rounds", []) if r.get("date")]
    return max(dates) if dates and max(dates) < today else today


def confirm_missing(listings: list, folder: Path) -> tuple[list, list[str]]:
    """Leave out a lot whose ad was missing in the previous run too. Returns this run's missing ads, to be kept
    beside the data for the next."""
    before = set(read(folder, COVERAGE).get("missing_ads", []))
    missing = sorted({x.url for x in listings if x.ad_missing})
    return [x for x in listings if not (x.ad_missing and x.url in before)], missing


def assemble(opened: list[dict], finished: list[dict], folder: Path, status: dict[str, dict],
             now: str, unread: set[tuple[str, str]] | None = None) -> tuple[list[dict], list[dict]]:
    """Join today's records with the previous run's. status is {source: {ok, count, note}}, already judged."""
    today = now[:10]
    was_open, was_past = read(folder, OPEN).get("listings", []), read(folder, PAST).get("listings", [])
    before = {s["name"]: s for s in read(folder, COVERAGE).get("sources", [])}
    cutoff = (date.fromisoformat(today) - timedelta(days=KEEP_DAYS)).isoformat()

    def standing_in(name: str) -> bool:
        s = status.get(name, {})
        if s.get("ok") or s.get("suspended"):  # sales the seller itself suspended are not on offer
            return False
        if s.get("held"):  # our copy of the list is older than what is already published
            return True
        return before.get(name, {}).get("last_ok", today) >= cutoff

    fresh = opened + finished
    found = identify(fresh, was_open + [r for r in was_past if r["id"] not in {o["id"] for o in was_open}], today)
    open_ids = {r["id"] for r in was_open}
    last = read(folder, COVERAGE).get("updated", "")[:10] or today
    outdated = read(folder, COVERAGE).get("rules") != documents.VERSION
    for record in opened:
        if old := found.get(record["id"]):
            _keep_unread(record, old, unread or set(), last, today, outdated)
    for record in opened:
        old = found.get(record["id"])
        if not old or record["id"] not in open_ids:
            continue
        lost = [s for s in old["sources"] if standing_in(s["name"]) and s["name"] not in _names(record)]
        if lost:  # keep what the failing source had told us
            record["sources"] += lost
            for key, value in old.items():
                if key in ("market", "ended", "origin") or key in record:
                    continue
                record[key] = value
                came = {k: v for k, v in old.get("origin", {}).items() if k == key or (key == "debts" and k.startswith("debt_"))}
                if came:  # a copied value still says where it came from
                    record["origin"] = record.get("origin", {}) | came
            _restore_rounds(record, lost, now)
            _reprice(record, now)

    shared = _shared_urls(fresh, was_open + was_past)
    taken_in = {key for r in fresh for key in _keys(r, shared)}

    def absorbed(old: dict) -> bool:
        """Its page is now part of another record, so it did not finish."""
        return any(key in taken_in for key in _keys(old, shared))

    past = [dict(r) for r in finished] + [r for r in opened if _stale(r, today, listed=True)]
    opened = [r for r in opened if not _stale(r, today, listed=True)]
    for old in was_open:
        if old["id"] in found or absorbed(old):
            continue
        record = {k: v for k, v in old.items() if k != "market"}
        if any(standing_in(n) for n in _names(record)) and _still_on(record, now) and not _stale(record, today):
            _reprice(record, now)
            opened.append(record)
        else:
            past.append(record)
    for record in past:
        record.setdefault("ended", found.get(record["id"], {}).get("ended") or _ended(record, today))
    here = {r["id"] for r in opened} | {r["id"] for r in past}
    past += [r for r in was_past if r["id"] not in here and r["id"] not in found and not absorbed(r)]
    oldest = (date.fromisoformat(today) - timedelta(days=PAST_DAYS)).isoformat()
    listed = {r["id"] for r in fresh}  # kept while still listed, or it would come back as new
    past = [r for r in past if r.get("ended", today) >= oldest or r["id"] in listed]
    past = sorted(past, key=lambda r: (r.get("ended", ""), r["id"]), reverse=True)[:PAST_MAX]
    for record in opened + past:  # what an earlier run said must not call a claimed property vacant
        if "posse_disputada" in record.get("flags", ()) and record.get("occupancy") != "ocupado":
            record.pop("occupancy", None)
    return opened, past


def fill_rates(records: list[dict]) -> dict[str, float]:
    return {name: round(100 * sum(map(has, records)) / len(records), 1) if records else 0.0
            for name, has in FILL.items()}


def coverage(opened: list[dict], past: list[dict], status: dict[str, dict], merged: int, before: dict,
             updated: str) -> dict:
    sources = []
    for name, s in sorted(status.items()):
        own = [r for r in opened if name in _names(r)]
        sources.append({"name": name, "ok": s["ok"], "count": s["count"], "open": len(own), "note": s["note"],
                        "last_ok": s.get("last_ok", ""), "last_ok_count": s.get("last_ok_count", 0),
                        "fill": fill_rates(own)})
    run = {"updated": updated, "listings": len(opened), "past": len(past), "merged": merged,
           "sources": {s["name"]: s["count"] for s in sources}, "fill": fill_rates(opened)}
    return {"updated": updated, "rules": documents.VERSION, "listings": len(opened), "past": len(past), "merged": merged,
            "fill": run["fill"], "sources": sources,
            "history": (before.get("history", []) + [run])[-HISTORY:]}


def _dump(value) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _write_listings(path: Path, head: dict, records: list[dict]) -> None:
    """One listing per line, in id order, so the daily commit stores only what changed."""
    lines = ",\n".join(_dump(r) for r in sorted(records, key=lambda r: r["id"]))
    text = _dump(head)[:-1] + ',"listings":[\n' + lines + ("\n" if lines else "") + "]}\n"
    _replace(path, text)


def _replace(path: Path, text: str) -> None:
    temp = path.with_suffix(".tmp")
    temp.write_text(text, encoding="utf-8")
    temp.replace(path)


def _check_city(record: dict) -> None:
    """The page matches cities by name: nothing but one of the municipalities is published, whoever said it."""
    city = record.get("city", "")
    if not city or city in geo.CITIES:
        return
    log.warning("city outside the state's municipalities: %r from %s", city[:60], ", ".join(sorted(_names(record))))
    if canonical := geo.canonical_city(city):
        record["city"] = canonical
    else:
        del record["city"]


def _check_areas(record: dict) -> None:
    """A "private area" that is the land's and exceeds everything built is the land's, wherever it was read."""
    private, land, total = (record.get(k) for k in ("area_private", "area_land", "area_total"))
    if private and land and total and record.get("kind") not in ("apartamento", "casa") and abs(private - land) < 1 and private > total * 2:
        del record["area_private"]
        record.get("origin", {}).pop("area_private", None)


def write(out: Path, previous: Path, opened: list[dict], past: list[dict], status: dict[str, dict], merged: int,
          caixa_date: str = "", missing_ads: list[str] | None = None, pictures: dict | None = None) -> dict:
    out = Path(out)
    updated = datetime.now(timezone.utc).isoformat(timespec="minutes")
    for record in (*opened, *past):
        _check_city(record)
        _check_areas(record)
        (record.get("geo") or {}).pop("door", None)  # only for the street photos, which drop it unless they failed
        record.pop("registry_office", None)  # always recomputed, so that a changed rule reaches old records
        if office := fields.registry_office(record.get("cartorio", ""), record.get("city", "")):
            record["registry_office"] = office
    before = read(previous, COVERAGE)
    caixa_date = caixa_date or read(previous, OPEN).get("caixa_date", "")
    report = coverage(opened, past, status, merged, before, updated)
    report["missing_ads"] = missing_ads or []
    if pictures:  # photos per stage, docs/photos.md
        report["photos"] = pictures
        report["history"][-1]["photos"] = pictures["stages"]
    pairs = leftovers(opened)
    catalogue = [p for p in pairs if p[2].startswith("catálogo")]
    others = [p for p in pairs if p not in catalogue]
    report["possible_duplicates"] = report["history"][-1]["possible_duplicates"] = len(others)
    report["possible_duplicates_in_catalogues"] = len(catalogue)  # distinct seller numbers, same address
    report["possible_duplicate_pairs"] = (others + catalogue)[:200]
    head = {"updated": updated} | ({"caixa_date": caixa_date} if caixa_date else {}) | {
        "sources": [{"name": s["name"], "ok": s["ok"], "count": s["open"]} | ({"note": s["note"]} if s["note"] else {})
                    for s in report["sources"]]}
    out.mkdir(parents=True, exist_ok=True)
    _write_listings(out / OPEN, head, opened)
    _write_listings(out / PAST, head, past)
    _replace(out / COVERAGE, json.dumps(report, ensure_ascii=False, indent=1) + "\n")
    return report
