"""What one listing's papers say about its building also holds for the other listings at that street number."""
import collections

from . import market, streets

KINDS = ("apartamento", "comercial")
ORIGIN = "predio"


def place(record: dict) -> tuple | None:
    """City, street and number, or None when the address names no single building."""
    address = record.get("address", "")
    city, street, number = market.key(record.get("city", "")), streets.of_address(address), streets.number_of(address)
    return (city, street, number) if city and street and number and record.get("kind") in KINDS else None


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
