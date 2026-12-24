"""Attach a reference price per m² to listings, from data/market.json (built by market_build.py).

A figure is used only for its own property type: an apartment price is never used for a house, land or shop.
No figure means no `market`, and therefore no return estimate. See docs/market.md.
"""
import bisect
import collections
import json
import re
from pathlib import Path

from . import streets, text

TABLE = Path(__file__).resolve().parent.parent / "data" / "market.json"
KINDS = ("apartamento", "casa", "terreno", "comercial", "garagem")
_ALIASES = {
    "recreio": "recreio dos bandeirantes",
    "freguesia de jacarepagua": "freguesia",
    "freguesia jacarepagua": "freguesia",
    "braz de pina": "bras de pina",
    "imperial de sao cristovao": "sao cristovao",
}
_FIELDS = ("ppm2", "n", "level", "source", "ref", "basis", "url", "area", "p25", "p75", "dominated")
# Upper limit, in m², of each size band; the last band is open. Chosen by backtest (docs/market.md).
BANDS = (45, 70, 100, 150, 220)
NARROW_KINDS = ("apartamento", "casa")
# Street and building figures did not help houses in the backtest, so only flats have them.
STREET_KINDS = ("apartamento",)


def band(area: float) -> int:
    return bisect.bisect_left(BANDS, area)


def key(name: str) -> str:
    """Comparable form of a city or neighbourhood name."""
    n = re.sub(r"\s+", " ", text.norm(name or "")).strip()
    return _ALIASES.get(n, n)


def load(path: Path = TABLE) -> dict:
    """{(city, neighbourhood, kind): entry}; neighbourhood is "" for a city-wide figure.

    Entries come in order of preference, so the first one for a key wins.
    """
    index: dict = {}
    for e in json.loads(path.read_text(encoding="utf-8"))["entries"]:
        index.setdefault((key(e["city"]), key(e.get("neighbourhood", "")), e["kind"]), e)
    return index


def load_narrow(path: Path = TABLE) -> dict:
    """Street and size-band medians of the city of Rio; see market_build.itbi_narrow."""
    return json.loads(path.read_text(encoding="utf-8")).get("narrow", {})


def load_buildings(path: Path = TABLE) -> dict:
    """Medians of single buildings of the city of Rio; see market_build.itbi_buildings."""
    return json.loads(path.read_text(encoding="utf-8")).get("buildings", {})


# A building whose sales sit under this share of the neighbourhood's median is mostly transfers that are not market
# sales (seen next to normal ones, at a third of the price), so its own figure is not used.
BUILDING_FLOOR = 0.5


def own_building(buildings: dict, neighbourhood: str, street: str, number: str, hood_ppm2: float) -> list | None:
    """[ppm2, n, median m², p25, p75] of the listing's own building, where it has a usable figure."""
    v = buildings.get(neighbourhood, {}).get(street, {}).get(number) if street and number else None
    return v if v and v[0] >= BUILDING_FLOOR * hood_ppm2 else None


def narrowest(groups: dict, street: str, area: float | None) -> tuple[str, list] | None:
    """(level, [ppm2, n, median m², p25, p75, and 1 when one building dominates]) of the best group of one neighbourhood and type, narrower than the whole.

    In order: the street at this size, the street, the size band of the neighbourhood.
    """
    b = str(band(area)) if area else None
    for level, s, size in (("rua", street, b), ("rua", street, ""), ("faixa", "", b)):
        if size is not None and (level == "faixa" or s) and (v := groups.get(s, {}).get(size)):
            return level, v
    return None


def find(index: dict, city: str, neighbourhood: str, kind: str, street: str = "", area: float | None = None,
         narrow: dict | None = None, buildings: dict | None = None, number: str = "") -> dict | None:
    c, b = key(city), key(neighbourhood)
    if not c:
        return None
    # City-wide figures exist only outside Rio, whose neighbourhoods are too unlike each other.
    e = (b and index.get((c, b, kind))) or index.get((c, "", kind))
    if not e:
        return None
    m = {f: e[f] for f in _FIELDS if f in e}
    # Narrower figures come from the same registry as the neighbourhood's, so only replace a figure of that registry.
    if narrow is not None and c == "rio de janeiro" and e["basis"] == "transaction":
        street = street if kind in STREET_KINDS else ""
        own = own_building(buildings or {}, b, street, number, e["ppm2"])
        found = ("predio", own) if own else narrowest(narrow.get(b, {}).get(kind, {}), street, area)
        if found:
            level, (ppm2, n, typical, p25, p75, *dominated) = found
            m.update(level=level, ppm2=ppm2, n=n, area=typical, p25=p25, p75=p75, ppm2_hood=e["ppm2"])
            m.pop("dominated", None)
            if dominated:
                m["dominated"] = True
    return m


# From this many lots at one street number, a neighbourhood median says little about each of them.
CROWDED = 5
_NUMBERED = re.compile(r"^(.*?(?:\bn[.ºo°]*\s*|,\s*)[1-9]\d*)\b")


def building(r: dict) -> tuple | None:
    """Street and number of a record, or None when the address has no number."""
    m = _NUMBERED.match(text.norm(r.get("address", "")))
    return (key(r.get("city", "")), m[1]) if m else None


def attach(records: list[dict]) -> None:
    """Add `market` to records in the data contract's format, where a fair reference exists."""
    index, narrow, buildings = load(), load_narrow(), load_buildings()
    lots = collections.Counter(building(r) for r in records)
    for r in records:
        area = r.get("area_private") or r.get("area_total")
        address = r.get("address", "")
        if m := find(index, r.get("city", ""), r.get("neighbourhood", ""), r.get("kind", ""), streets.of_address(address),
                     area, narrow, buildings, streets.number_of(address)):
            b = building(r)
            if b and lots[b] >= CROWDED:
                m["units"] = lots[b]
            r["market"] = m
