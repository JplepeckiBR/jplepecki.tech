"""Attach a reference price per m² to listings, from data/market.json (built by market_build.py).

A figure is used only for its own property type: an apartment price is never used for a house, land or shop.
No figure means no `market`, and therefore no return estimate. See docs/market.md and docs/market-value.md.
"""
import bisect
import collections
import json
import math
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
_FIELDS = ("ppm2", "n", "level", "source", "ref", "basis", "url", "area")
# Upper limit, in m², of each size band; the last band is open.
BANDS = (45, 70, 100, 150, 220)
SIZE_ORIGIN = 75
SIZE_RANGE = (15, 1500)
MODEL_KINDS = ("apartamento", "casa")

# Error of each kind of figure: (median, 80th percentile), in percent, as measured by market_backtest on real sales
# the figure had not seen. Documented in docs/market-value.md; change them only with a new backtest.
ERRORS = {
    "predio": (11, 25),       # 5 sales or more in the same building
    "predio_poucas": (13, 27),  # 3 or 4
    # The next four are for a building that never sold.
    "rua": (19, 37),          # 10 sales or more in the street
    "bairro": (23, 43),
    "bairro_misto": (36, 55),  # a neighbourhood whose prices do not form one market
    # Flats over HUGE m²: few, and unlike the rest of the street. On the dearest streets the model runs ~30% low.
    "enorme_predio": (18, 43),
    "enorme": (25, 45),
    "enorme_orla_predio": (26, 48),
    "enorme_orla": (37, 55),
    "casa": (26, 54),
    "comercial": (29, 54),
    "terreno": (37, 72),
    "garagem": (18, 40),
    # No register of sales to test against: only checked against bank appraisals.
    "anuncio": (24, 45),
    "anuncio_cidade": (30, 50),
}
FEW_IN_BUILDING = 5
MANY_IN_STREET = 10
MIXED = 0.17
HUGE = 300
DEAR_STREET = 1.5


def band(area: float) -> int:
    return bisect.bisect_left(BANDS, area)


def stretch(number: str) -> int:
    """Part of a street a door number is in: long avenues change along the way."""
    return int(number) // 200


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


def load_model(path: Path = TABLE) -> dict:
    """Effects of the price model of the city of Rio; see market_model.published."""
    return json.loads(path.read_text(encoding="utf-8")).get("model", {})


def model_price(model: dict, hood: str, kind: str, area: float, street: str = "", number: str = "") -> dict | None:
    """R$/m² of a flat or house in the city of Rio, and what it is made of. None where there are too few sales.

    `hood_ppm2` is the neighbourhood's price at this size; `street` and `building` are what each one multiplies it by.
    """
    h = model.get("hoods", {}).get(hood, {}).get(kind)
    if not h or not area:
        return None
    size = math.log(min(max(area, SIZE_RANGE[0]), SIZE_RANGE[1]) / SIZE_ORIGIN)
    base = model["level"][kind] + h["e"] + h["slope"] * size + h["bands"][band(area)]
    effect, sales, stretches, buildings = h["streets"].get(street) or (0, 0, {}, {})
    if number:
        effect += stretches.get(str(stretch(number))) or 0
    own, own_sales = buildings.get(number) or (0, 0)
    return {"ppm2": math.exp(base + effect + own), "hood_ppm2": math.exp(base), "street": math.exp(effect),
            "building": math.exp(own), "n_building": own_sales, "n_street": sales, "n_hood": h["n"],
            "area": h["area"], "size": area, "spread": h["spread"], "f": h.get("f_building" if own_sales else "f", 1)}


def hood_of(model: dict, hood: str, kind: str, street: str, number: str) -> str:
    """The neighbourhood whose sales on this street are at this door number.

    Long roads cross neighbourhoods and advertisements name the wrong one (Estrada da Gávea, 681 is in São Conrado).
    It moves only when the street has sales in both, none here near the number, and just one other place has them.
    A stretch with too few sales to publish an effect is listed with null: here, even one sale is reason to stay.
    """
    def streets_of(name):
        return model["hoods"].get(name, {}).get(kind, {}).get("streets", {})

    here = streets_of(hood).get(street)
    if not here or not number or str(stretch(number)) in here[2]:
        return hood
    others = [name for name in model["hoods"] if name != hood
              and (streets_of(name).get(street) or (0, 0, {}, {}))[2].get(str(stretch(number))) is not None]
    return others[0] if len(others) == 1 else hood


def error_class(kind: str, p: dict) -> str:
    """Which of ERRORS a price of the model falls in."""
    if kind == "casa":
        return "casa"
    if p["size"] > HUGE:
        return "enorme" + ("_orla" if p["street"] >= DEAR_STREET else "") + ("_predio" if p["n_building"] else "")
    if p["n_building"]:
        return "predio" if p["n_building"] >= FEW_IN_BUILDING else "predio_poucas"
    if p["spread"] > MIXED:
        return "bairro_misto"
    return "rua" if p["n_street"] >= MANY_IN_STREET else "bairro"


def _error(e: dict, m: dict, kind: str, p: dict | None) -> tuple[int, int]:
    if p:
        name = error_class(kind, p)
        if name.startswith("enorme"):  # measured on their own: the neighbourhood's factor is about ordinary flats
            return ERRORS[name]
        return tuple(round(v * p["f"]) for v in ERRORS[name])
    if e["basis"] == "asking":
        return ERRORS["anuncio" if m["level"] == "bairro" else "anuncio_cidade"]
    return ERRORS[{"apartamento": "bairro"}.get(kind, kind)]


def find(index: dict, city: str, neighbourhood: str, kind: str, street: str = "", area: float | None = None,
         model: dict | None = None, number: str = "") -> dict | None:
    c, b = key(city), key(neighbourhood)
    if not c:
        return None
    rio = c == "rio de janeiro"
    if rio and model and kind in MODEL_KINDS:
        b = hood_of(model, b, kind, street, number)
    # City-wide figures exist only outside Rio, whose neighbourhoods are too unlike each other.
    e = (b and index.get((c, b, kind))) or index.get((c, "", kind))
    if not e:
        return None
    m = {f: e[f] for f in _FIELDS if f in e}
    p = None
    if rio and model and kind in MODEL_KINDS and e["basis"] == "transaction" and area:
        p = model_price(model, b, kind, area, street, number)
    if p:
        level = "predio" if p["n_building"] else "rua" if p["n_street"] >= MANY_IN_STREET else "bairro"
        m.update(level=level, ppm2=round(p["ppm2"]), n=p[{"predio": "n_building", "rua": "n_street"}.get(level, "n_hood")],
                 area=p["area"], ppm2_hood=round(p["hood_ppm2"]))
        for name in ("street", "building"):
            if abs(p[name] - 1) >= 0.005:
                m[f"x_{name}"] = round(p[name], 3)
        if b != key(neighbourhood):
            m["hood"] = e["neighbourhood"]
    m["err"], m["err80"] = _error(e, m, kind, p)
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
    index, model = load(), load_model()
    lots = collections.Counter(building(r) for r in records)
    for r in records:
        area = r.get("area_private") or r.get("area_total")
        address = r.get("address", "")
        if m := find(index, r.get("city", ""), r.get("neighbourhood", ""), r.get("kind", ""), streets.of_address(address),
                     area, model, streets.number_of(address)):
            b = building(r)
            if b and lots[b] >= CROWDED:
                m["units"] = lots[b]
            r["market"] = m
