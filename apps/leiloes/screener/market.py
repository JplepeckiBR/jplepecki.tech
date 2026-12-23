"""Attach a reference price per m² to listings, from data/market.json (built by market_build.py).

A figure is used only for its own property type: an apartment price is never used for a house, land or shop.
No figure means no `market`, and therefore no return estimate. See docs/market.md.
"""
import collections
import json
import re
from pathlib import Path

from . import text

TABLE = Path(__file__).resolve().parent.parent / "data" / "market.json"
KINDS = ("apartamento", "casa", "terreno", "comercial", "garagem")
_ALIASES = {
    "recreio": "recreio dos bandeirantes",
    "freguesia de jacarepagua": "freguesia",
    "freguesia jacarepagua": "freguesia",
    "braz de pina": "bras de pina",
    "imperial de sao cristovao": "sao cristovao",
}
_FIELDS = ("ppm2", "n", "level", "source", "ref", "basis", "url", "area")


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


def find(index: dict, city: str, neighbourhood: str, kind: str) -> dict | None:
    c, b = key(city), key(neighbourhood)
    if not c:
        return None
    # City-wide figures exist only outside Rio, whose neighbourhoods are too unlike each other.
    e = (b and index.get((c, b, kind))) or index.get((c, "", kind))
    return {f: e[f] for f in _FIELDS if f in e} if e else None


# From this many lots at one street number, a neighbourhood median says little about each of them.
CROWDED = 5
_NUMBERED = re.compile(r"^(.*?(?:\bn[.ºo°]*\s*|,\s*)[1-9]\d*)\b")


def building(r: dict) -> tuple | None:
    """Street and number of a record, or None when the address has no number."""
    m = _NUMBERED.match(text.norm(r.get("address", "")))
    return (key(r.get("city", "")), m[1]) if m else None


def attach(records: list[dict]) -> None:
    """Add `market` to records in the data contract's format, where a fair reference exists."""
    index = load()
    lots = collections.Counter(building(r) for r in records)
    for r in records:
        if m := find(index, r.get("city", ""), r.get("neighbourhood", ""), r.get("kind", "")):
            b = building(r)
            if b and lots[b] >= CROWDED:
                m["units"] = lots[b]
            r["market"] = m
