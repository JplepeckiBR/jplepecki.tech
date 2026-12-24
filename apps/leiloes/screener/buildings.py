"""Facts of the building, found by street and number: the year in another flat's papers, the storeys in the city's survey."""
import collections
import functools
import json
import re
from pathlib import Path

from . import geo, market, streets

STOREYS = Path(__file__).resolve().parent.parent / "data" / "predios.json"  # buildings_build.py
KINDS = ("apartamento", "comercial")
ORIGIN = "predio"
SURVEYED = 2013  # a building finished later is not the one the survey saw


# "Rua B", "Rua 12", "Rua Dezesseis": every other subdivision has one.
_GENERIC = re.compile(r"^\S+ (?:projetada )?(?:\w{1,2}|\d+|um|dois|tres|quatro|cinco|seis|sete|oito|nove|dez|onze|doze|treze|quatorze|catorze|quinze"
                      r"|deze\w+|dezoito|(?:vinte|trinta|quarenta|cinquenta)(?: e \w+)?|sem nome|projetada)$")


@functools.cache
def city_table() -> dict:
    """{street: {number: storeys}} for Rio; a name that two or more streets share has null."""
    return json.loads(STOREYS.read_text(encoding="utf-8"))


def place(record: dict) -> tuple | None:
    """City, street and number, or None when the address names no single building. With the neighbourhood when the
    city has several streets of that name."""
    address = record.get("address", "")
    city, street, number = market.key(record.get("city", "")), streets.of_address(address), streets.number_of(address)
    if not (city and street and number) or record.get("kind") not in KINDS:
        return None
    if _GENERIC.match(street) or (record["city"] == geo.RIO and city_table().get(street, {}) is None):
        hood = market.key(record.get("neighbourhood", ""))
        return (city, street, number, hood) if hood else None
    return (city, street, number)


def attach(records: list[dict], known: list[dict] = ()) -> int:
    """Give each flat the year its building was finished, when the listings at that address agree on one.
    `known` are listings that teach but are not changed, such as finished ones. Returns how many it filled."""
    for r in records:  # always worked out again, so that a corrected year reaches the neighbours
        if r.get("origin", {}).get("built") == ORIGIN:
            del r["built"], r["origin"]["built"]
            if not r["origin"]:
                del r["origin"]
    years = collections.defaultdict(set)
    for r in (*records, *known):
        if r.get("built") and r.get("origin", {}).get("built") != ORIGIN and (where := place(r)):
            years[where].add(r["built"])
    filled = 0
    for r in records:
        found = years.get(place(r), ())
        if "built" not in r and len(found) == 1:  # blocks of different years: which one is this flat's?
            r["built"] = next(iter(found))
            r["origin"] = r.get("origin", {}) | {"built": ORIGIN}
            filled += 1
    return filled


def highest_unit(record: dict) -> int:
    """The floor a flat's number implies: 1704 is on the 17th. 0 when it implies none."""
    m = re.search(r"\b(?:apto|sala)\s+(\d{3,4})\b", record.get("complement", ""), re.I)
    return int(m[1]) // 100 if m else 0


def attach_storeys(records: list[dict], table: dict | None = None) -> int:
    """Add `storeys` to flats in the city of Rio, unless the flat itself shows the survey saw another building."""
    table = city_table() if table is None else table
    filled = 0
    for r in records:
        r.pop("storeys", None)
        where = place(r)
        if not where or r.get("city") != geo.RIO or r.get("built", 0) >= SURVEYED:
            continue
        storeys = (table.get(where[1]) or {}).get(where[2])
        floor = re.match(r"(\d+)º", r.get("floor", ""))
        if storeys and max(highest_unit(r), int(floor[1]) if floor else 0) <= storeys + 1:  # some count from the ground floor
            r["storeys"] = storeys
            filled += 1
    return filled
