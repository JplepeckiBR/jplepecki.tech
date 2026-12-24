"""Merge the listings of one property, from every source and auction round, into one record.

The output record follows docs/data-contract.md. A false merge hides a property, so every rule needs
positive evidence, and any sign of a different unit blocks it.
"""
import re
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import datetime
from itertools import combinations
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from . import facts, text
from .models import Listing

# Catalogues of the owner's own stock: two of their pages are two properties, however alike.
CATALOGUE = re.compile(r"\b(caixa|banco|itau|santander|bradesco|inter|emgea|pan|bb)\b")
_STREET_WORD = re.compile(r"\b(rua|r\.|avenida|av\b|estrada|estr\.|travessa|praca|alameda|rodovia|largo|ladeira)")
NOTICES = re.compile(r"\bsindicato\b")  # reprints of other people's auctions
AGGREGATORS = re.compile(r"\b(leilao imovel|aggregator|agregador)\b")

_CPF = re.compile(r"(?<!\d)\d{3}\s?\.?\s?\d{3}\s?\.?\s?\d{3}\s?[-–/]?\s?\d{2}(?!\d)")
_EMAIL = re.compile(r"\S+@\S+")
_PERSONAL = re.compile(r"(?i)\b(cpf|esp[óo]lio d[eo]|executad[oa]s?|propriet[áa]ri[oa]s?|r[ée]u)\b.*")
_CASE = re.compile(r"\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}")


def now_sp() -> str:
    return datetime.now(ZoneInfo("America/Sao_Paulo")).strftime("%Y-%m-%d %H:%M")


def over(date: str, now: str) -> bool:
    """A date without a time is over only once the day has passed."""
    return bool(date) and date < (now if len(date) > 10 else now[:10])


def scrub(s: str, limit: int = 200) -> str:
    """Free text that goes public: no CPF, no e-mail, nothing that introduces a person."""
    s = _PERSONAL.sub("", _EMAIL.sub("", _CPF.sub("", s or "")))
    return " ".join(s.split()).strip(" ,;:-–(")[:limit].rstrip()


def link(url: str) -> str:
    """The URL if it is safe to publish, else ""."""
    url = (url or "").strip()
    if not url.lower().startswith(("https://", "http://")):
        return ""
    url = url.replace(" ", "%20")
    return url if urlsplit(url).netloc and not re.search(r"[\s\"'<>`]", url) else ""


# --- address normalisation ---------------------------------------------------------------------

_STREET_TYPES = ("rua r avenida av avn avda estrada estr est travessa tv trav praca pca pc alameda al rodovia rod "
                 "largo ladeira beco boulevard caminho").split()
# Titles and particles that sources write, abbreviate or drop at will.
_DROP = set("""de da do das dos e d general gal gen professor prof professora profa doutor dr doutora dra coronel
cel marechal mal mar almirante alm alte brigadeiro brig engenheiro eng senador sen deputado dep presidente pres
visconde visc barao conde marques dom padre pe capitao cap tenente ten sargento sgt major maj ministro min
embaixador emb comandante com desembargador des atriz ator""".split())
_SAME_WORD = {"sta": "santa", "sto": "santo", "s": "sao", "gov": "governador", "pref": "prefeito",
              "ver": "vereador", "jorn": "jornalista", "jd": "jardim", "vl": "vila"}
_TYPE_RE = re.compile(r"(?<![\w-])(" + "|".join(sorted(_STREET_TYPES, key=len, reverse=True)) + r")\b\.?\s+")
_END = re.compile(r"[,;()|–—/]|\s-\s|\bn\s*[o°º]?\.?\s*(?=\d|s/?n\b)|\bnumero\b|\bs/n\b|\b(?=\d+\s*(?:,(?!\s*n\b)|$|[–—-]\s|\s(?:apartamento|apto|bloco|sala|loja|casa)\b))"
                  r"|\b(?:apto?|apartamento|bloco|bl|lote|lt|quadra|qd|casa|cs|sala|loja|unidade|km)\b\.?\s*\d")
_FILLER = set("a o de da do das dos e em no na com n".split())
_NUMBER = re.compile(r"[\s,;–-]*(?:(?:numero|n\s*[o°º]?)\.?\s*)?(\d{1,6})(?!\d|\s*(?:m2|vagas?|quartos?|qtos?|andar))")


def street_number(address: str) -> tuple[str, str]:
    """(street name without type, titles or accents, house number); "" when not stated."""
    t = re.sub(r"\(.*?\)", " ", text.norm(address))
    t = re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", t)  # 2.930 -> 2930
    t = re.sub(r"\b(gal|gen|prof|dr|cel|mal|alm|alte|brig|eng|sen|dep|pres|visc|cap|ten|sgt|maj|min|emb|des|sta|sto|s)\.",
               r"\1 ", t)
    m = _TYPE_RE.search(t)
    if m:
        t = t[m.end():]
    # A street may be called "Rua 4", so its first word never ends the name.
    end = _END.search(t, 1)
    while end and not t[:end.start()].strip():
        end = _END.search(t, end.end() + 1)
    name, rest = (t[:end.start()], t[end.start():]) if end else (t, "")
    if not m and not re.match(r"\s*(,|n\b|no\b|n°|numero)", rest):
        return "", ""  # not a street address
    words = [_SAME_WORD.get(w, w) for w in re.findall(r"[a-z0-9]+", name)]
    words = [w for w in words if w not in _DROP] or words
    name = re.sub(r"([a-z])\1", r"\1", " ".join(words))  # Vasconcellos = Vasconcelos
    number = _NUMBER.match(rest)
    return name, (number.group(1).lstrip("0") if number and name else "")


_NOT_A_UNIT = r"(?!\d|\s*(?:m2|m\b|metros|vagas?\b|quartos?\b|qtos?\b|dorm|suites?\b|pavimentos?\b)|[.,]\d)"
_MARK = r"(?:\s*n\s*[o°º]?\.?)?"
# Keywords are followed by anything but a letter: Caixa writes "BL2", "CS08", "LT1".
_UNIT = {
    "apt": r"\b(?:apartamento|apto|apt|ap|unidade|unid|und|cobertura|cob|flat|sala|loja|sl|lj)(?![a-z])\.?"
           + _MARK + r"\s*(\d{1,5}(?:[a-z]\d{1,4})?(?:\s?-?\s?[a-h]\b)?)" + _NOT_A_UNIT,
    "casa": r"\b(?:casa|cs)(?![a-z])\.?" + _MARK + r"\s*(\d{1,4}(?:\s?-?\s?[a-h]\b)?)" + _NOT_A_UNIT,
    "block": r"\b(?:(?:bloco|blc|bl|torre|tr)(?![a-z])|t(?=\s\d{1,2}\b))\.?" + _MARK
             + r"\s*(t?\d{1,3}[a-z]?\b|[a-z]\d{0,2}\b)",
    "lot": r"\b(?:lote|lt)(?![a-z])\.?" + _MARK + r"\s*(\d{1,5}(?:-?[a-z]\d?)?)\b" + _NOT_A_UNIT,
    "quadra": r"\b(?:quadra|qda|qd)(?![a-z])\.?" + _MARK + r"\s*(\d{1,4}[a-z]?|[a-z]{1,2})\b",
}


def _plain(s: str) -> str:
    return re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", text.norm(s))


def _clean_unit(v: str) -> str:
    v = re.sub(r"[\s-]", "", v)
    return re.sub(r"^t(?=\d)", "", v).lstrip("0") or "0"  # tower "T1" is block 1


def units(x: Listing) -> dict[str, str]:
    """Unit, block, lot and block of land, from the address first. "Lote 9" in a title is the auction's lot."""
    found = {}
    where = [_plain(s) for s in (x.address, x.complement, x.title)]
    for key, pattern in _UNIT.items():
        for s in where[:2] if key in ("lot", "quadra") else where:
            if m := re.search(pattern, s):
                found[key] = _clean_unit(m.group(1))
                break
    if "apt" not in found and "casa" not in found:
        # "Rua Correa Dutra, nº 99, 803": a bare number right after the house number is the unit.
        for s in where:
            if _TYPE_RE.search(s) and (m := re.search(r",\s*(?:n[o°º.]*\s*)?\d{1,5}\s*,\s*(\d{3,4})\s*(?=,|$)", s)):
                found["apt"] = _clean_unit(m.group(1))
                break
    if "apt" not in found and "casa" not in found:
        # The notice's text often names the unit when the headline does not. Only if it names just one.
        apts = {_clean_unit(v) for v in re.findall(
            r"\b(?:apartamento|apto|cobertura)\b\.?(?:\s*n\s*[o°º]?\.?\s*(?=\d)|\s+(?=\d{3,4}\b))"
            r"(\d{1,5})" + _NOT_A_UNIT, _plain(x.description))}
        if len(apts) == 1:
            found["apt"] = apts.pop()
    return found


@dataclass
class Item:
    x: Listing
    source: str
    city: str
    hood: str
    street: str
    number: str
    units: dict
    areas: list
    matricula: str
    office: str
    case: str
    pal: str  # number of the approved land-parcelling plan
    cep: str
    rank: int
    catalogue: bool
    ref: str  # the bank's own property number
    dates: set = field(default_factory=set)  # with the hour
    days: set = field(default_factory=set)

    @property
    def unit_known(self) -> bool:
        return bool(self.units.keys() & {"apt", "casa", "lot"})


def item(x: Listing) -> Item:
    street, number = street_number(x.address)
    if not street:
        street, number = street_number(x.title)
        # A headline such as "Loja 17m²" names no street.
        if not number and not _STREET_WORD.search(text.norm(x.title)):
            street = ""
    source = text.norm(x.source)
    areas = [a for a in (x.area_private, x.area_total) if a] or ([x.area_land] if x.area_land else [])
    if not areas:
        areas = [float(v.replace(".", "").replace(",", ".")) for v in
                 re.findall(r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)\s*m(?:2|²)", x.title.lower())[:1]]
    cases = [x.case_number] if x.case_number else list(dict.fromkeys(_CASE.findall(x.description)))
    if len(cases) > 1 and not NOTICES.search(source):
        cases = []  # a notice opens with its own case; elsewhere several numbers could be anyone's liens
    partner = source == "portal zuk" and "portalzuk.com" not in x.url
    return Item(
        x=x, source=source, city=text.norm(x.city), hood=text.norm(x.neighbourhood), street=street, number=number,
        units=units(x), areas=areas, matricula=re.sub(r"\D", "", x.matricula).lstrip("0"),
        office=next(iter(re.findall(r"\d+", x.cartorio)), ""),
        case=re.sub(r"\D", "", cases[0]) if cases else "",
        pal=next((re.sub(r"\D", "", v) for v in re.findall(
            r"\bpal\b\.?\s*(?:n[o°º.]*\s*)?(\d[\d.]{3,6})", text.norm(f"{x.address} {x.title}"))), ""),
        cep=re.sub(r"\D", "", x.cep),
        rank=2 if partner or AGGREGATORS.search(source) else 1 if NOTICES.search(source) else 0,
        catalogue=bool(CATALOGUE.search(source)),
        ref=x.bank_ref,
        dates={d for d in (x.date_1, x.date_2) if len(d) > 10},
        days={d[:10] for d in (x.date_1, x.date_2) if d},
    )


# --- matching ----------------------------------------------------------------------------------

def _close(a: float, b: float, tolerance: float) -> bool:
    return abs(a - b) <= tolerance * max(a, b)


def _same_area(a: Item, b: Item, tolerance: float = 0.015) -> bool:
    return any(_close(p, q, tolerance) for p in a.areas for q in b.areas)


def _same(p, q, tolerance: float = 0.005) -> bool:
    return bool(p and q) and _close(p, q, tolerance)


def _cut_short(a: Item, b: Item) -> bool:
    """A page that writes "Apto 1.007" can reach us as "Apto 1": the text ends on the thousands digit."""
    short, long = sorted((a, b), key=lambda i: len(i.units.get("apt", "")))
    s, full = short.units.get("apt", ""), long.units.get("apt", "")
    return bool(s and len(full) >= 4 and s == full[:-3]
                and re.search(rf"\b(?:apto?|apartamento)\.?\s*{s}$", _plain(short.x.address))
                and short.case and short.case == long.case and short.days & long.days and _same_area(short, long)
                and _same_street(short, long) and short.number == long.number)


def _unit_clash(a: Item, b: Item) -> bool:
    keys = [k for k in a.units.keys() & b.units.keys() if a.units[k] != b.units[k]]
    return bool(keys) and not (keys == ["apt"] and _cut_short(a, b))


def _same_address_unit(a: Item, b: Item) -> bool:
    return bool(a.number and a.number == b.number and _same_street(a, b) and _unit_equal(a, b)
                and not _unit_clash(a, b))


def _two_offers(a: dict, b: dict) -> bool:
    """One auctioneer selling on two pages at another valuation, or under another case at another price:
    two offers, even of one room (a second creditor, or that room alone and inside a larger lot)."""
    if a["appraisal"] and b["appraisal"] and not _close(a["appraisal"], b["appraisal"], 0.02):
        return True
    return bool(a["case"] and b["case"] and a["case"] != b["case"]
                and a["price"] and b["price"] and not _close(a["price"], b["price"], 0.005))


def _offer(x: Listing, case: str) -> dict:
    return {"appraisal": x.appraisal, "case": case, "price": x.price_1}


def _twins(a: Item, b: Item) -> bool:
    """Two sites selling one property at one price to the cent, on one street, with a detail mistyped:
    the house number or the area (same matrícula), or the matrícula (same number, unit and area)."""
    if a.source == b.source or a.catalogue or b.catalogue or _unit_clash(a, b) or not _same_street(a, b):
        return False
    if not a.city or a.city != b.city or not a.x.price_1 or a.x.price_1 != b.x.price_1:
        return False
    if len(a.case) == len(b.case) == 20 and a.case != b.case:  # leave it to the case rule of hard_conflict
        return False
    if "garagem" in (a.x.kind, b.x.kind) and a.x.kind != b.x.kind:
        return False
    if a.matricula and a.matricula == b.matricula:
        return not (a.office and b.office and a.office != b.office)
    return _same_address_unit(a, b) and a.units == b.units and _same_area(a, b, 0.001)


def _letters(x: Listing) -> dict[str, str]:
    """"Loja B", "Sala A": the units that a letter alone names."""
    where = _plain(f"{x.address} | {x.complement}")
    return dict(re.findall(r"\b(loja|sala|apto|apartamento|casa|bloco)\s+([a-h])\b(?!\s*\d)", where))


def _units_agree(a: Item, b: Item) -> bool:
    """No unit both name differently; "207-B" at one broker is "207" at another."""
    for k in a.units.keys() & b.units.keys():
        p, q = sorted((a.units[k], b.units[k]), key=len)
        if p != q and not re.fullmatch(rf"{re.escape(p)}[a-z]", q):
            return False
    p, q = _letters(a.x), _letters(b.x)
    return all(p[k] == q[k] for k in p.keys() & q.keys())


_UNIT_WORDS = {"apartamento": "apto", "apto": "apto", "apt": "apto", "ap": "apto", "unidade": "unidade",
               "sala": "sala", "salas": "salas", "sl": "sala", "loja": "loja", "lojas": "lojas", "lj": "loja",
               "sobreloja": "sobreloja", "sobrelojas": "sobrelojas", "casa": "casa", "cs": "casa", "bloco": "bloco",
               "bl": "bloco", "torre": "bloco", "vaga": "vaga", "vagas": "vagas", "grupo": "grupo", "box": "box",
               "quiosque": "quiosque", "galpao": "galpao", "lote": "lote", "lt": "lote", "quadra": "quadra",
               "qd": "quadra", "cobertura": "cobertura"}
_NAMED = re.compile(r"\b(" + "|".join(sorted(_UNIT_WORDS, key=len, reverse=True)) + r")(?![a-z])\.?\s*"
                    r"(?:n[o°º]?\.?\s*(?=\d))?(\d+(?:\s?-?\s?[a-z](?![a-z]))?|[a-z](?![a-z]))")
_BUILDING = re.compile(r"\s*(condominio|edificio|ed|edf|residencial|shopping|centro comercial)\b")
_NOT_A_NAME = re.compile(r"\b(fundos|frente|terreo|sobrado|anexo|pavimento|andar|lado|parte)\b")


def _named_units(a: Item, places: set[str]) -> tuple[set, bool]:
    """(the units the address names after the street number, whether everything written there was understood)."""
    address = _plain(a.x.address)
    after = re.split(rf"(?<!\d){a.number}(?!\d)", address, maxsplit=1)[1:] if a.number else []
    units, understood = set(), True
    for part in re.split(r"[,;|()/]|\s[-–—]\s", f"{after[0] if after else ''} , {_plain(a.x.complement)}"):
        units |= {(_UNIT_WORDS[w], re.sub(r"[\s-]", "", v).lstrip("0")) for w, v in _NAMED.findall(part)}
        part = re.sub(r"\bcep\b.*|\d{5}-?\d{3}", " ", _NAMED.sub(" ", part))
        for place in sorted(places, key=len, reverse=True):
            part = re.sub(rf"\b{re.escape(place)}\b", " ", part)
        if _BUILDING.match(part) and not _NOT_A_NAME.search(part) and not re.search(r"\d", part):
            continue  # a building's name says nothing about which unit
        understood &= not set(re.findall(r"[a-z0-9]+", part)) - {"e", "de", "do", "da", "no", "n", "rj", "brasil"}
    return units, understood


def _same_direct_sale(a: Item, b: Item) -> str:
    """One direct sale offered by two brokers, each with its own closing day: the same city and the same price
    to the cent, and either the same matrícula ("matricula") or the same street, number and unit ("address")."""
    if a.source == b.source or not (a.x.direct_sale or b.x.direct_sale) or a.x.share != b.x.share:
        return ""
    if not a.city or a.city != b.city or not _units_agree(a, b):
        return ""
    if not {a.x.price_1, a.x.price_2} - {None} & {b.x.price_1, b.x.price_2}:
        return ""
    if len(a.case) == len(b.case) == 20 and a.case != b.case:
        return ""
    if "garagem" in (a.x.kind, b.x.kind) and a.x.kind != b.x.kind:
        return ""
    if a.office and b.office and a.office != b.office:
        return ""
    if a.street and b.street and (not _same_street(a, b) or a.number and b.number and a.number != b.number):
        return ""
    if a.matricula and b.matricula:
        return "matricula" if a.matricula == b.matricula else ""
    if not (a.number and a.number == b.number and _same_street(a, b)):
        return ""
    places = {p for x in (a, b) for p in (x.city, x.hood) if p} | {"rio de janeiro"}
    (p, understood), (q, also) = _named_units(a, places), _named_units(b, places)
    # An address alone needs both ads to name the same units and nothing else; or the case and the area as well.
    if not (p == q and understood and also and a.units == b.units) and not (
            len(a.case) == 20 and a.case == b.case and _same_area(a, b, 0.001)):
        return ""
    # A bank's list holds many equal units: there only a price with cents is telling.
    if (a.catalogue or b.catalogue) and all(p == int(p) for p in (a.x.price_1, b.x.price_1) if p):
        return ""
    return "address"


def hard_conflict(a: Item, b: Item) -> bool:
    """These cannot be one property."""
    # The bank numbers each property once, which settles it whatever the two ads say.
    if a.ref and b.ref:
        return a.ref != b.ref
    if _twins(a, b) or _same_direct_sale(a, b) == "matricula":
        return False
    # Notices and aggregators republish one lot with corrections, so this is only for a seller's own pages.
    if not a.rank and not b.rank and a.source == b.source and a.x.url.split("#")[0] != b.x.url.split("#")[0]:
        if _two_offers(_offer(a.x, a.case), _offer(b.x, b.case)):
            return True
    if _unit_clash(a, b):
        return True
    # "page#1" and "page#2" are two items that one notice sells.
    if a.x.url != b.x.url and a.x.url.split("#")[0] == b.x.url.split("#")[0] and "#" in a.x.url + b.x.url:
        return True
    same_case = bool(a.case and a.case == b.case)
    # Under one case number, the full address and unit outweigh a source that guessed the city wrong.
    if a.city and b.city and a.city != b.city and not (same_case and _same_address_unit(a, b)):
        return True
    if a.matricula and b.matricula and a.matricula != b.matricula:
        return True
    # Another case is another property, unless the unit or the matrícula shows it is the same one.
    if (len(a.case) == len(b.case) == 20 and a.case != b.case
            and not (_same_address_unit(a, b) or a.matricula and a.matricula == b.matricula)):
        return True
    # Like against like: a private area is not comparable with a total one.
    for f in ("area_private", "area_total", "area_land"):
        p, q = getattr(a.x, f), getattr(b.x, f)
        if p and q and not _close(p, q, 0.08):
            # Some sites print the private area as the total one.
            if f == "area_total" and (b.x.area_private is None and _same(q, a.x.area_private, 0.06)
                                      or a.x.area_private is None and _same(p, b.x.area_private, 0.06)):
                continue
            return True
    if a.street and a.street == b.street and a.number and b.number and a.number != b.number:
        return True
    kinds = {a.x.kind, b.x.kind}
    if "garagem" in kinds and kinds & {"apartamento", "casa", "terreno"}:
        return True
    if kinds == {"apartamento", "terreno"}:
        return True
    if a.catalogue and b.catalogue and a.source == b.source and a.x.url != b.x.url:
        return not (a.matricula and a.matricula == b.matricula and a.office == b.office)
    return False


def _unit_equal(a: Item, b: Item) -> bool:
    """The same flat or house; the same lot only when neither names a flat or house (a lot can hold several)."""
    homes = ("apt", "casa")
    if a.units.keys() & set(homes) or b.units.keys() & set(homes):
        return any(a.units.get(k) and a.units.get(k) == b.units.get(k) for k in homes) or _cut_short(a, b)
    return bool(a.units.get("lot") and a.units.get("lot") == b.units.get("lot"))


def _same_headline(a: Item, b: Item) -> bool:
    """A notice usually reprints the auctioneer's headline, with the address added."""
    p, q = sorted((set(re.findall(r"\w+", text.norm(i.x.title))) - _FILLER for i in (a, b)), key=len)
    return len(p) >= 4 and len(p & q) >= 0.9 * len(p)


def _one_building(a: Item, b: Item) -> bool:
    """A house one site calls a flat or a building: one street number, area and minimum, no unit, no other case."""
    return bool(a.source != b.source and not (a.case and b.case and a.case != b.case) and a.number and a.number == b.number and _same_street(a, b)
                and not a.units and not b.units and _same_area(a, b, 0.001) and "garagem" not in (a.x.kind, b.x.kind)
                and {a.x.price_1, a.x.price_2} & {b.x.price_1, b.x.price_2} - {None})


def soft_conflict(a: Item, b: Item) -> bool:
    """Enough to distrust a match made from the address or the case number."""
    if a.areas and b.areas and not _same_area(a, b, 0.08):
        return True
    if a.x.appraisal and b.x.appraisal and not _close(a.x.appraisal, b.x.appraisal, 0.3):
        return True
    known = {a.x.kind, b.x.kind} - {"", "outro"}
    if len(known) == 2 and known != {"casa", "terreno"} and not _one_building(a, b):
        return True
    # One case number, or one street, number and unit, outweighs how a source guessed the neighbourhood.
    same_place = a.case and a.case == b.case or (
        a.number and a.number == b.number and _same_street(a, b) and _unit_equal(a, b))
    return not same_place and bool((a.cep and b.cep and a.cep != b.cep) or (a.hood and b.hood and a.hood != b.hood))


def _same_street(a: Item, b: Item) -> bool:
    if not a.street or not b.street:
        return False
    # "Oswaldo Cruz" and "Osvaldo Cruz" are one street.
    p, q = sorted((a.street.replace("w", "v").split(), b.street.replace("w", "v").split()), key=len)
    return p == q or (len(p) >= 2 and q[-len(p):] == p)  # "Lúcio Costa" / "Prefeito Lúcio Costa"


def match(a: Item, b: Item) -> int:
    """0 = no; 3 and 4 = a registry, number or link match; 1 and 2 = a match open to the soft checks."""
    if hard_conflict(a, b):
        return 0
    if a.ref and a.ref == b.ref:
        return 4
    if _twins(a, b) or _same_direct_sale(a, b) == "matricula":
        return 3
    if a.x.url == b.x.url:
        if a.source != b.source:
            return 4
        return 4 if (a.street, a.number, a.x.price_1) == (b.street, b.number, b.x.price_1) else 0
    streets_clash = a.street and b.street and not _same_street(a, b)
    # Matrícula numbers repeat between registry offices. A city mismatch that got this far was proven wrong.
    if (a.matricula and a.matricula == b.matricula and a.city and b.city
            and not (a.office and b.office and a.office != b.office)
            and (not streets_clash or (a.office and a.office == b.office))):
        return 3
    if a.catalogue and b.catalogue and a.source == b.source:
        return 0
    if soft_conflict(a, b):
        return 0
    if _same_direct_sale(a, b):
        return 1
    unit_equal = _unit_equal(a, b)
    area = _same_area(a, b)
    appraisal = _same(a.x.appraisal, b.x.appraisal)
    price = _same(a.x.price_1, b.x.price_1) or _same(a.x.price_2, b.x.price_2)
    date = bool(a.dates & b.dates)
    # A notice that gives no street, and the auctioneer's own page of it: one auctioneer, hour, both prices,
    # appraisal and share.
    if (not (a.street and b.street) and a.city == b.city and a.x.kind == b.x.kind and a.x.share == b.x.share
            and bool(NOTICES.search(a.source)) != bool(NOTICES.search(b.source)) and text.norm(a.x.auctioneer)
            and text.norm(a.x.auctioneer) == text.norm(b.x.auctioneer) and appraisal and a.x.price_2
            and a.x.price_1 == b.x.price_1 and a.x.price_2 == b.x.price_2 and a.x.date_1 == b.x.date_1):
        return 1
    # One lot of one parcelling plan, described by sources that may not give its street.
    if a.pal and a.pal == b.pal and a.city == b.city and area and appraisal and a.source != b.source:
        return 1
    if a.case and a.case == b.case and _same_street(a, b) and (a.number == b.number or not a.number or not b.number):
        if unit_equal or area or appraisal or price:
            return 2
        # A second publication of one notice (same day and hour) or a correction to it (same day),
        # with nothing that tells them apart.
        correction = any(re.search(r"\b(aditamento|retificacao|errata)\b", text.norm(i.x.title)) for i in (a, b))
        other_value = a.x.appraisal and b.x.appraisal and not appraisal
        if a.source == b.source and a.number and not other_value and (date or correction and a.days & b.days):
            return 1
    if not (_same_street(a, b) and a.number == b.number and (a.number or (unit_equal and "lot" in a.units))):
        return 0
    if unit_equal:
        return 2 if area or appraisal or price or date else 0
    if a.source == b.source:  # one site, two pages, no unit: only an exact repost counts
        return 1 if area and appraisal and date and text.norm(a.x.title) == text.norm(b.x.title) else 0
    if area and appraisal:
        return 1
    # Two sites asking the same price to the cent at one street number, on the same day; a house
    # is alone at its number, so there one side may lack the date.
    # Bank catalogues are left out: they hold many equal flats in one building.
    exact = any(p and p == q for p, q in ((a.x.price_1, b.x.price_1), (a.x.price_2, b.x.price_2)))
    houses = a.x.kind == b.x.kind == "casa" and not (a.days and b.days)
    if exact and not (a.catalogue or b.catalogue) and (a.days & b.days or houses):
        return 1
    if area and a.unit_known == b.unit_known and NOTICES.search(f"{a.source} {b.source}") and _same_headline(a, b):
        return 0 if a.x.appraisal and b.x.appraisal and not appraisal else 1
    if (a.unit_known != b.unit_known) and appraisal and date:
        return 1
    # A notice with no unit of its own that announces the same day at the same number.
    notice, other = (a, b) if NOTICES.search(a.source) else (b, a)
    if (NOTICES.search(notice.source) and not other.catalogue and not notice.unit_known and a.days & b.days
            and (date or not (a.dates and b.dates)) and not (a.x.appraisal and b.x.appraisal and not appraisal)):
        return 1
    return 0


def _keys(a: Item):
    yield "url", a.x.url
    if a.ref:
        yield "ref", a.ref
    if a.matricula:
        yield "mat", a.matricula, a.city
    if a.pal:
        yield "pal", a.pal
    if a.x.auctioneer and a.x.date_1 and a.x.price_1:
        yield "auction", text.norm(a.x.auctioneer), a.x.date_1, a.x.price_1
    if a.street:
        yield "addr", a.street.split()[-1], a.number
        if a.case:
            yield "case", a.street.split()[-1], a.case


def groups(listings: list[Listing]) -> list[list[Listing]]:
    items = [item(x) for x in listings]
    blocks = defaultdict(list)
    for i, a in enumerate(items):
        for key in _keys(a):
            blocks[key].append(i)
    edges = {}
    for members in blocks.values():
        for i, j in combinations(members, 2):
            if (i, j) not in edges and (strength := match(items[i], items[j])):
                edges[i, j] = strength

    # A listing that does not say its unit, and fits two different units, joins neither.
    weak = defaultdict(set)
    for (i, j), strength in edges.items():
        if strength < 3:
            weak[i].add(j)
            weak[j].add(i)
    def two_lots(p: int, q: int) -> bool:
        """Two pages of one auctioneer that do not match each other are two lots."""
        a, b = items[p], items[q]
        return (a.source == b.source and not NOTICES.search(a.source) and a.x.url != b.x.url
                and (min(p, q), max(p, q)) not in edges)

    ambiguous = {i for i, near in weak.items() if not items[i].unit_known and any(
        hard_conflict(items[p], items[q]) or soft_conflict(items[p], items[q]) or two_lots(p, q)
        for p, q in combinations(near, 2))}

    cluster = [[i] for i in range(len(items))]
    for (i, j), strength in sorted(edges.items(), key=lambda e: (-e[1], e[0])):
        if strength < 3 and (i in ambiguous or j in ambiguous):
            continue
        a, b = cluster[i], cluster[j]
        if a is b:
            continue
        # No chain may join two listings that conflict with each other.
        if any(hard_conflict(items[p], items[q])
               or (strength < 3 and (soft_conflict(items[p], items[q]) or two_lots(p, q)))
               for p in a for q in b):
            continue
        a.extend(b)
        for k in b:
            cluster[k] = a
    unique = {id(c): c for c in cluster}
    return [[items[k].x for k in sorted(c)] for c in unique.values()]


# --- one record from a group --------------------------------------------------------------------

def _rounds(x: Listing) -> list[dict]:
    out = []
    for n, date, low in ((1, x.date_1, x.price_1), (2, x.date_2, x.price_2)):
        if date or low:
            out.append({"n": n} | ({"date": date} if date else {}) | ({"min": low} if low else {}))
    return out


def price_of(rounds: list[dict], now: str) -> tuple[float | None, int | None]:
    """The lowest minimum among rounds that are not over yet; the last one when all are over."""
    priced = [r for r in rounds if r.get("min")]
    if not priced:
        return None, None
    live = [r for r in priced if not over(r.get("date", ""), now)]
    best = min(live, key=lambda r: r["min"]) if live else priced[-1]
    return best["min"], best["n"]


def is_open(x: Listing, now: str) -> bool:
    dates = [d for d in (x.date_1, x.date_2) if d]
    return not x.closed and (not dates or any(not over(d, now) for d in dates))


def _soonest(x: Listing, now: str) -> tuple:
    """Orders offers by the next round still to come; on one day, the one with more rounds left, then with an hour."""
    ahead = [d for d in (x.date_1, x.date_2) if d and not over(d, now)]
    if not ahead:
        return (1, "", 0, False, "")
    day = min(d[:10] for d in ahead)
    d = min((d for d in ahead if d[:10] == day), key=lambda d: (len(d) <= 10, d))
    return (0, day, -len(ahead), len(d) <= 10, d)


def _computed(x: Listing, n: int) -> bool:
    """A figure worked out from a general percentage, not stated for the lot. Grupo Lance fills its second round
    with half the first."""
    if x.origin.get(f"price_{n}") == "calculado":
        return True
    return n == 2 and x.source == "Grupo Lance" and bool(x.price_1 and x.price_2 and _close(x.price_2, x.price_1 / 2, 0.001))


def _agreed_minimums(rounds: list[dict], lead: Listing, peers: list[Listing]) -> bool:
    """Where ads of one sale ask different minimums for a round, set it: the seller's own figure, else one stated
    for the lot over one computed from a general rule, else the higher, the safer mistake for a buyer."""
    differed = False
    for r in rounds:
        n = r["n"]
        ads = [x for x in (lead, *peers) if len(_rounds(x)) == len(rounds)]
        said = [(x, getattr(x, f"price_{n}")) for x in ads
                if getattr(x, f"price_{n}") and (x is lead or x.date_1 or x.date_2 or x.source == "Caixa")]
        # The platform's one price of today answers the last round an auctioneer lists, and a computed one.
        if n == len(rounds):
            said += [(x, x.price_1) for x in peers if len(_rounds(x)) == 1 and x.price_1
                     and (x.current_price or x.direct_sale and _computed(lead, n))]
        if not r.get("min") or not said or not _differ([v for _, v in said], 0.005):
            continue
        r["min"] = max([v for x, v in said if x.source == "Caixa"] or [v for x, v in said if not _computed(x, n)]
                       or [v for _, v in said])
        differed = True
    return differed


def _rolls(date: str, days: set[str]) -> bool:
    """Another site's copy of Comprei's moving "Até" day: that day, with no hour of its own."""
    return date[:10] in days and date[10:].strip() in ("", "23:59")


def phase_price(rounds: list[dict], now: str) -> tuple[float | None, int | None] | None:
    """A direct sale's two phases follow each other: today's price is the first still open, not the lowest."""
    if not (len(rounds) == 2 and all(r.get("date") and r.get("min") for r in rounds)
            and rounds[1]["min"] < rounds[0]["min"] and rounds[0]["date"][:10] <= rounds[1]["date"][:10]):
        return None
    current = next((r for r in rounds if not over(r["date"], now)), rounds[-1])
    return current["min"], current["n"]


def _differ(values, tolerance: float) -> bool:
    values = [v for v in values if v]
    return bool(values) and not _close(min(values), max(values), tolerance)


def clean_address(address: str, neighbourhood: str = "") -> str:
    a = re.sub(r"[,.\s]*(Rio de Janeiro\s*[/,-]?\s*(RJ)?)\s*$", "", " ".join((address or "").split()), flags=re.I)
    if neighbourhood:
        a = re.sub(rf"\s*[,–-]\s*{re.escape(neighbourhood)}\s*$", "", a, flags=re.I)
    return scrub(a.strip(" ,."), 140)


def _case_number(x: Listing) -> str:
    m = _CASE.search(x.case_number)
    return m.group(0) if m else re.sub(r"[^\d./-]", "", x.case_number)[:30]


def _photo_rank(url: str) -> int:
    """Clean first; then Caixa's; then a street picture under a promo; then a map with auction text on it."""
    for rank, part in enumerate(("caixa.gov.br/fotos/", "leiloeiropublico.com.br/", "rafaelcoutinho.lel.br/"), 1):
        if part in url:
            return rank
    return 0


def _facts(x: Listing) -> int:
    """How much an ad states, for ranking. What the seller may refuse, and the value beside it, are no facts;
    nor does what facts.py reads decide whose address or terms are shown."""
    copies = {"registry_page", "registry_issued", "registry_acts"}  # nor does a copy of the matrícula
    beside = {"flags": {"sujeito_aprovacao"}, "origin": {*facts.NAMES, *copies}}
    return sum(bool(set(v) - beside[k] if k in beside else v)
               for k, v in vars(x).items() if k != "price_suggested" and k not in facts.NAMES and k not in copies)


def _at_minimum(members: list[Listing], now: str) -> tuple[list[Listing], dict[int, Listing]]:
    """Another site quoting the suggested value of a sale is not disagreeing with the minimum the first says it
    takes: it is read at that minimum. Returns the members and {id of a restated one: the ad as published}."""
    stated = [x for x in members if x.price_suggested and x.price_1]
    stated = [x for x in stated if is_open(x, now)] or ([] if any(is_open(x, now) for x in members) else stated)
    out, published = [], {}
    for x in members:
        low = next((s.price_1 for s in stated if not x.price_suggested and not x.price_2 and x.price_1
                    and _close(x.price_1, s.price_suggested, 0.005)), None)
        out.append(replace(x, price_1=low) if low else x)
        if low:
            published[id(out[-1])] = x
    return out, published


def merge(members: list[Listing], now: str | None = None) -> tuple[dict, bool]:
    """(record, still open). The most authoritative source wins; the others fill what it leaves out,
    except the terms of sale, which all come from the one offer whose next round is soonest."""
    now = now or now_sp()
    members, published = _at_minimum(members, now)
    ranked = sorted((item(x) for x in members), key=lambda i: (
        not is_open(i.x, now),
        not i.x.share,  # who states the share for sale quotes its price; others may quote the whole property
        i.rank, not any(d and not over(d, now) for d in (i.x.date_1, i.x.date_2)), -_facts(i.x), i.x.url))
    every = [i.x for i in ranked]
    # A finished lot supplies nothing to one still on sale: the newer publication wins.
    best = [x for x in every if is_open(x, now)] or every
    # The price, the rounds, the appraisal and the modality are one offer's terms, so one listing states them all.
    place = {id(i.x): (not i.x.share, i.rank) for i in ranked}
    offers = [x for x in best if _rounds(x)]
    # A platform's undated price of today gives way to a broker who states the day of the same sale.
    dated = any(d and not over(d, now) for x in offers for d in (x.date_1, x.date_2))
    lead = min(offers, key=lambda x: (place[id(x)][0], id(x) in published, dated and x.current_price, place[id(x)][1],
                                      not (x.price_1 or x.price_2), _soonest(x, now))) if offers else None
    if lead:
        every = [lead] + [x for x in every if x is not lead]
    record, origin = {}, {}

    def first(name: str, value=None):
        for x in best:
            v = value(x) if value else getattr(x, name)
            if v not in (None, "", [], {}):
                if x.origin.get(name, "anuncio") != "anuncio":
                    origin[name] = x.origin[name]
                return v
        return None

    def put(key, v):
        if v not in (None, "", [], {}):
            record[key] = v

    # The sale is described by the offer whose terms are shown, then by others of that same sale: another court
    # case's auctioneer, notice or debts say nothing about this one.
    if lead:
        # A lead without a case takes the one of the ads that could be its sale: undated, or on one of its days.
        days = {d[:10] for d in (lead.date_1, lead.date_2) if d}
        near = [lead] if lead.case_number else [
            x for x in best if not (x.date_1 or x.date_2) or days & {x.date_1[:10], x.date_2[:10]}]
        cases = {_case_number(x) for x in near if x.case_number}
        same_sale = [lead] + [x for x in best if x is not lead and (not x.case_number or cases == {_case_number(x)})]
    else:
        same_sale = best
    # Another court's auction of this matrícula that is over: whether it sold is unknown, and its figures are not
    # ours. The lead may state no case; the sale's other ads say which one it is.
    elsewhere = []
    ours = [i for i in ranked if any(i.x is x for x in same_sale)]
    mine = {i.case for i in ours if len(i.case) == 20}
    if lead and len(mine) == 1:
        deeds = {(i.matricula, i.office, i.city) for i in ours if i.matricula and i.office}
        elsewhere = [i.x for i in ranked if i not in ours and not is_open(i.x, now) and len(i.case) == 20
                     and i.case not in mine and (i.matricula, i.office, i.city) in deeds]

    def of_sale(name: str, value=None):
        for x in same_sale:
            v = value(x) if value else getattr(x, name)
            if v not in (None, "", [], {}):
                if x.origin.get(name, "anuncio") != "anuncio":
                    origin[name] = x.origin[name]
                return v
        return None

    put("kind", first("kind", lambda x: "" if x.kind == "outro" else x.kind) or "outro")
    if any(_two_storey_home(x) for x in best):
        record["kind"] = "casa"
    elif record["kind"] == "terreno" and any(_built_on_land(x) for x in best):
        record["kind"] = "outro"
    address = lambda x: clean_address(x.address, x.neighbourhood)
    # A real street address from anyone beats a headline from the most authoritative.
    put("address", first("address", lambda x: address(x) if street_number(x.address)[0] else "")
        or first("address", address))
    for key, limit in (("complement", 80), ("condo", 80), ("neighbourhood", 60), ("city", 60),
                       ("seller", 100), ("auctioneer", 100), ("cartorio", 100)):
        get = lambda x, k=key, n=limit: scrub(getattr(x, k), n)
        pick = of_sale(key, get) if key in ("auctioneer", "neighbourhood") else None
        put(key, pick or first(key, get))  # a place, unlike a sale, is the same in every court case
    put("cep", first("cep", lambda x: d if len(d := re.sub(r"\D", "", x.cep)) == 8 else ""))
    def terms(name: str, differ) -> object:
        """The shown ad's, else what the other ads of the same sale agree on. Never another sale's."""
        said = [(x, v) for x in same_sale if (v := getattr(x, name))]
        if not said:
            return None
        if differ([v for _, v in said]):
            disputed.add(name)
            if not lead or said[0][0] is not lead:
                # An "appraisal" that only repeats the ad's own price does not dispute one stated apart from it.
                said = [(x, v) for x, v in said if name == "appraisal" and v not in (x.price_1, x.price_2)]
                if not said or differ([v for _, v in said]):
                    return None
        x, v = said[0]
        if x.origin.get(name, "anuncio") != "anuncio":
            origin[name] = x.origin[name]
        return v

    disputed = set()
    put("appraisal", terms("appraisal", lambda values: _differ(values, 0.01)))
    put("commission", of_sale("commission", lambda x: x.commission or None))
    for key in ("area_private", "area_total", "area_land", "share"):
        put(key, first(key, lambda x, k=key: getattr(x, k) or None))
    # One source's "total" that is another's ground is the ground.
    total, land = record.get("area_total"), record.get("area_land")
    if record["kind"] not in ("terreno", "rural") and total and land and _close(total, land, 0.005) and not any(x.area_total == x.area_land == total for x in best):
        del record["area_total"]
    for key in ("bedrooms", "suites", "parking", *facts.NAMES):
        put(key, first(key))

    dates_differ = False
    opened = comprei = False
    if lead:
        rounds = _rounds(lead)
        # Sources that disagree on a date are flagged, so that the buyer checks.
        for n in (1, 2):
            ahead = [d for x in best if (d := getattr(x, f"date_{n}")) and not over(d, now)]
            dates_differ |= len({d[:10] for d in ahead}) > 1
        peers = [x for x in same_sale if x is not lead and x.share == lead.share]
        # An ad with no date at all may be left over from another sale: it does not set a figure.
        if _agreed_minimums(rounds, lead, peers):
            disputed.add("price")
        price, n = price_of(rounds, now)
        # The federal platform sells by proposal, in up to two phases. A round's date is when its phase ends:
        # Grupo Lance says "Encerramento 1ª praça", Silva Leilões' platform "DataHoraEncerramento"; Rafael Coutinho
        # only "Data do Leilão", taken as published. Its own page's "Até <date>" rolls forward and is never used.
        group = [x for x in same_sale if x.share == lead.share]
        comprei = any(x.comprei for x in group)
        # The platform's own page, as Leiloeiro Público republishes it, gives the floor: the lowest price the sale can
        # reach, also before it opens. It is no evidence of today's price. Where sources disagree about the phase in
        # course, the higher price stands until they agree.
        phased = []
        if comprei:
            today = next((x for x in group if x.current_price and x.price_1), None)
            floor = today.price_1 if today else 0
            rolling = {x.rolling for x in group if x.rolling}
            # Every ad of this sale that dates two phases says when they end, whatever share it prices.
            ended = [x for x in every if x not in same_sale and not x.closed and not is_open(x, now)
                     and (not x.case_number or _case_number(x) == (_case_number(lead) or _case_number(x)))]
            dated = [x for x in (*same_sale, *ended)
                     if not x.current_price and x.date_1 and x.date_2 and not _rolls(x.date_2, rolling)]
            # Those of the share on sale with a lower second price say what the phases ask.
            two = [x for x in dated if x.share == lead.share and x.price_1 and x.price_2
                   and x.price_2 < x.price_1 * 0.999]
            if two and any(not over(x.date_2, now) for x in two):
                first_price = max(x.price_1 for x in two)
                later_price = max(floor, *(x.price_2 for x in two))  # never a drop below the floor
                if later_price < first_price * 0.999:
                    phased = two
        if phased:
            # An ad that states when the phases open and end says when the first ends, over a bare auction date. With
            # none, it ends on the latest day any ad gives, the higher price standing until then. The second ends on
            # the earliest day after it.
            stated = [x.date_1 for x in dated if x.start_1]
            end_1 = min(stated) if stated else max(x.date_1 for x in dated)
            ends_2 = [x.date_2 for x in dated if x.date_2 > end_1]
            end_2 = min(ends_2) if ends_2 else max(x.date_2 for x in dated)
            opens_1 = max((x.start_1 for x in dated if x.start_1 and x.start_1 < end_1), default="")
            opens_2 = min((x.start_2 for x in dated if x.start_2 and x.start_2 >= end_1), default="")
            rounds = []
            for n, end, start, ask in ((1, end_1, opens_1, first_price), (2, end_2, opens_2, later_price)):
                days = [getattr(x, f"date_{n}") for x in dated]  # one ad still in the phase is disagreement too
                dates_differ |= len({d[:10] for d in days}) > 1 and not all(over(d, now) for d in days)
                rounds.append({"n": n, "date": end} | ({"start": start} if start else {}) | {"min": ask})
            price, n = phase_price(rounds, now) or price_of(rounds, now)
            disputed.discard("price")
            if (any(_differ([getattr(x, f"price_{k}") for x in phased], 0.005) for k in (1, 2))
                    or any(x.price_2 < later_price * 0.995 for x in phased)
                    or today and not any(_close(floor, r["min"], 0.005) for r in rounds)):
                disputed.add("price")
            # The ad that agrees with the platform's own figure, else the higher.
            lead = next((x for x in phased if floor and x.price_1 == first_price and _close(x.price_2, floor, 0.005)),
                        None) or max(phased, key=lambda x: (x.price_1, x.price_2))
        elif comprei:
            # One price: two dates at it are two ads, or two days, of one phase. Open until the earliest of the
            # days the copies give as their last. The price is the highest an ad of this sale asks now.
            live = [x for x in group if not x.current_price and is_open(x, now)]
            ends = [max(days) for x in live if (days := [
                d for d in (x.date_1, x.date_2) if d and not over(d, now) and not _rolls(d, rolling)])]
            dates_differ |= len({d[:10] for d in ends}) > 1
            quoted = [(x, p) for x in live if (p := (phase_price(_rounds(x), now) or price_of(_rounds(x), now))[0])]
            asked_now = [p for _, p in quoted] + ([floor] if floor else [])
            price, n = (max(asked_now) if asked_now else price), 1
            if _differ(asked_now, 0.005):
                disputed.add("price")
            rounds = [{"n": 1} | ({"date": min(ends)} if ends else {}) | {"min": price}] if price else []
            shown = [x for x, p in quoted if _close(p, price, 0.005)]
            if shown or today:
                lead = today if today and _close(floor, price, 0.005) else (
                    next((x for x in shown if x.date_1 or x.date_2), None) or shown[0])
                opened = True
        if comprei and lead:
            same_sale = [lead] + [x for x in same_sale if x is not lead]
            every = [lead] + [x for x in every if x is not lead]
        # A direct sale outside the platform has no phases: the appraisal above the opening proposal is no price.
        elif (len(rounds) == 2 and any(x.sale == "venda_direta" or x.direct_sale for x in same_sale)
                and rounds[0].get("min") and rounds[1].get("min") and rounds[1]["min"] < rounds[0]["min"]
                and record.get("appraisal") and _close(rounds[0]["min"], record["appraisal"], 0.005)):
            rounds = [rounds[1] | {"n": 1}]
            price, n = rounds[0]["min"], 1
            disputed.discard("price")
        direct = comprei or any(x.sale == "venda_direta" or x.direct_sale for x in same_sale[:1])
        if direct and (current := phase_price(rounds, now)):
            price, n = current
        put("rounds", rounds)
        put("price", price)
        put("price_round", n)
        # What each dated ad of this sale asks today, against what is shown.
        asked = [price_of(_rounds(x), now)[0] for x in peers if x.date_1 or x.date_2 or x.direct_sale]
        if not phased and price and any(v and not _close(v, price, 0.005) for v in asked):
            disputed.add("price")

    sale = "venda_direta" if comprei else next((x.sale for x in same_sale if x.sale), "")
    put("sale", sale or ("venda_direta" if any(x.direct_sale for x in same_sale) else "leilao"))
    put("modality", terms("modality", lambda values: len(set(values)) > 1))
    put("occupancy", first("occupancy", lambda x: x.occupancy if x.occupancy in ("livre", "ocupado") else ""))
    if "occupancy" not in record:  # who was said to live there, in another court's auction of this flat
        put("occupancy", next((x.occupancy for x in elsewhere if x.occupancy == "ocupado"), ""))
    put("debts", {k: v for k, v in (("iptu", of_sale("debt_iptu")), ("condo", of_sale("debt_condo")),
                                    ("iptu_amount", of_sale("debt_iptu_amount")),
                                    ("condo_amount", of_sale("debt_condo_amount"))) if v})
    for key in ("financing", "fgts"):
        put(key, of_sale(key))
    put("matricula", first("matricula", lambda x: scrub(x.matricula, 30) if re.search(r"\d", x.matricula) else ""))
    if number := record.get("matricula"):  # one source may drop the letter another keeps: "47069-A"
        record["matricula"] = next((x.matricula for x in best if re.fullmatch(rf"{re.escape(number)}-[A-Z]", x.matricula)),
                                   number)
    put("case_number", (_case_number(lead) if lead else "") or of_sale("case_number", _case_number))
    # Caixa's one picture usually shows the building from the street, so an auctioneer's go first; but not those of
    # the two that print their banner over the picture.
    pictures = dict.fromkeys(u for x in best for p in x.photos if (u := link(p)))
    put("photos", sorted(pictures, key=_photo_rank)[:6])
    illustrative = {u for x in best if x.photos_illustrative for p in x.photos if (u := link(p))}
    put("photos_illustrative", [u for u in record.get("photos", []) if u in illustrative])
    put("edital_url", of_sale("edital_url", lambda x: link(x.edital_url)))
    # A file of its own first; else the page of the notice where the copy starts. The day is that same file's.
    if copy := min((x for x in best if link(x.registry_url)), key=lambda x: not x.registry_issued, default=None):
        put("registry_url", link(copy.registry_url))
    elif copy := next((x for x in best if x.registry_page and link(x.edital_url)), None):
        put("registry_url", f"{link(copy.edital_url).split('#')[0]}#page={copy.registry_page}")
        origin["registry_url"] = "edital"
    if copy and copy.registry_issued and copy.origin.get("registry_issued") == origin.get("registry_url", "matricula"):
        put("registry_issued", copy.registry_issued)
        origin["registry_issued"] = copy.origin["registry_issued"]
    put("registry_acts", of_sale("registry_acts"))
    for key in ("furnished", "luxury"):
        if any(getattr(x, key) for x in best):
            record[key] = True

    flags = [f for x in best for f in x.flags]
    if elsewhere:
        flags.append("outro_leilao")
    # A day proposals open is no deadline, yet another ad closing on another day still calls for a check.
    opening = {x.opens for x in best if x.opens}
    if dates_differ or (opening and any(
            not x.opens and (x.direct_sale or x.date_1 and x.date_1[:10] not in opening) for x in best)):
        flags.append("data_divergente")
    if record.get("share") and record["share"] < 100:
        flags.append("fracao")
    # That the seller may refuse the minimum is said of one offer: of the one whose price is shown, or of none.
    refusable = "sujeito_aprovacao" in flags and lead and record.get("price") and lead.price_1 == record["price"]
    flags = [f for f in flags if f != "sujeito_aprovacao"]
    if refusable and "sujeito_aprovacao" in lead.flags:
        flags.append("sujeito_aprovacao")
        if lead.price_suggested and lead.price_suggested > record["price"]:
            record["price_suggested"] = lead.price_suggested
    if (disputed
            or _differ([x.appraisal for x in best], 0.01)
            or any(_differ([getattr(x, f"price_{n}") for x in best
                            if getattr(x, f"date_{n}")[:10] == getattr(lead or best[0], f"date_{n}")[:10]], 0.01)
                   for n in (1, 2))):
        flags.append("preco_divergente")
    if any(_differ([getattr(x, f) for x in best], 0.02) for f in ("area_private", "area_total")):
        flags.append("area_divergente")
    # A listing must never say "vacant" beside someone else's claim to possess it.
    if "posse_disputada" in flags and record.get("occupancy") != "ocupado":
        record.pop("occupancy", None)
    if "fracao" in flags:  # a share is on sale, and says so: nothing is left to check
        flags = [f for f in flags if f != "penhora_parcial"]
    put("flags", sorted(set(flags)))

    sources = {}
    for x in every:
        url = link(x.url)
        sources.setdefault((x.source, url), {"name": x.source, "url": url} | {
            k: getattr(published.get(id(x), x), k) for k in ("price_1", "price_2", "date_1", "date_2")
            if getattr(x, k) and not any(x is old for old in elsewhere)})
    # The first source is the one whose price is shown.
    record["sources"] = list(sources.values())
    if opened:
        record["sources"].sort(key=lambda s: s["url"] != link(lead.url))
    if origin:
        record["origin"] = {{"debt_iptu": "debts", "debt_condo": "debts"}.get(k, k): v for k, v in origin.items()}
    # A suspension at the original source outranks a reprint that still shows the lot.
    closed_at_origin = all(i.x.closed for i in ranked if i.rank == min(r.rank for r in ranked))
    return record, any(is_open(x, now) for x in every) and not closed_at_origin


_SEVERAL = re.compile(r"\s*(salas|lojas|terrenos|lotes|apartamentos|casas|imoveis|galpoes|predios|unidades|vagas)\b")


def _two_storey_home(x: Listing) -> bool:
    """A whole two-storey building described room by room, with bedrooms and a kitchen, is a house."""
    t = text.norm(x.description)
    return bool(re.search(r"\bpredio de (dois|2) pavimentos\b", t) and re.search(r"\bquartos\b", t)
                and re.search(r"\bcozinha\b", t) and not re.search(r"\b(loja|sala comercial|apartamento)s?\b", t))


def _built_on_land(x: Listing) -> bool:
    """"1.136m² de terreno e 642m² de área construída": not bare land, though what stands there is not said."""
    return x.kind == "terreno" and bool(re.search(r"\d\s*m2 de (area )?construid", text.norm(x.title)))


def _whole_lot(x: Listing) -> None:
    """A lot of several units, priced far above the appraisal beside it: that appraisal, and the area, are one unit's."""
    if (_SEVERAL.match(text.norm(x.title)) and x.appraisal and x.price_1 and x.appraisal < 0.8 * x.price_1):
        x.appraisal = x.area_private = x.area_total = x.area_land = None


def dedupe(listings: list[Listing], now: str | None = None) -> tuple[list[dict], list[dict]]:
    """(open records, finished records)."""
    now = now or now_sp()
    opened, finished = [], []
    for x in listings:
        _whole_lot(x)
    # Sites are matched on what each asks: the suggested value, where one also states a lower minimum.
    asked = [(replace(x, price_1=x.price_suggested) if x.price_suggested else x, x) for x in listings if link(x.url)]
    stated = {id(y): x for y, x in asked}
    for group in groups([y for y, _ in asked]):
        members = [stated[id(y)] for y in group]
        record, live = merge(members, now)
        (opened if live else finished).append(record)
    return opened, finished


def leftovers(records: list[dict]) -> list[tuple[str, str, str]]:
    """Self-check on what is about to be published: (id, id, why) for pairs that still look like one property.

    Two rows of one seller's catalogue are two properties by the seller's own numbering; their reason starts
    with "catálogo" so that they can be counted apart.
    """
    items = []
    for r in records:
        source = r["sources"][0]
        x = Listing(source["name"], source["url"], "", **{k: r[k] for k in (
            "address", "complement", "city", "matricula", "cartorio", "case_number") if k in r})
        numbers = {s["url"].partition("hdnimovel=")[2].lstrip("0") for s in r["sources"]} - {""}
        x.bank_ref = numbers.pop() if len(numbers) == 1 else ""
        items.append((r["id"], item(x)))
    offers = {}
    for r in records:
        case = re.sub(r"\D", "", r.get("case_number", ""))
        for s in r["sources"]:
            name = text.norm(s["name"])
            if not (NOTICES.search(name) or AGGREGATORS.search(name)):
                offers.setdefault(r["id"], {})[name] = (s["url"], {
                    "appraisal": r.get("appraisal"), "case": case, "price": s.get("price_1")})

    def separate(i: str, j: str) -> bool:
        p, q = offers.get(i, {}), offers.get(j, {})
        return any(p[k][0] != q[k][0] and _two_offers(p[k][1], q[k][1]) for k in p.keys() & q.keys())

    blocks = defaultdict(list)
    for rid, a in items:
        if a.street and a.number and a.unit_known:
            blocks["unidade", a.street, a.number].append((rid, a))
        if a.matricula:
            blocks["matrícula", a.matricula, a.city].append((rid, a))
        if a.case and a.street:
            blocks["processo", a.case, a.street].append((rid, a))
    found = {}
    for (why, *_), members in blocks.items():
        for (i, a), (j, b) in combinations(members, 2):
            units_differ = any(a.units[k] != b.units[k] for k in a.units.keys() & b.units.keys())
            proven_apart = a.matricula and b.matricula and a.matricula != b.matricula
            proven_apart = proven_apart or (a.ref and b.ref and a.ref != b.ref)
            same = {
                "unidade": a.city == b.city and not units_differ and _unit_equal(a, b) and not proven_apart,
                "matrícula": not (a.office and b.office and a.office != b.office),
                "processo": not units_differ and not proven_apart
                            and (a.number == b.number or not a.number or not b.number),
            }[why]
            if same and not separate(i, j):
                if a.catalogue and a.source == b.source:
                    why_pair = f"catálogo: {why}"
                else:
                    why_pair = why
                found.setdefault(tuple(sorted((i, j))), why_pair)
    return [(i, j, why) for (i, j), why in sorted(found.items())]
