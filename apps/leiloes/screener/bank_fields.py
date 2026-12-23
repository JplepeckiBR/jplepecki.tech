"""Field helpers for the bank-sale scrapers."""
import re

from . import fields, geo, text


def area(v) -> float | None:
    """A number of square metres; 0 means "not stated". Accepts 1234.5, "1.234,50" and "1234.50"."""
    if isinstance(v, str):
        v = v.strip().rstrip(".,")
        if "," in v:
            v = v.replace(".", "").replace(",", ".")
    try:
        return float(v) or None
    except (TypeError, ValueError):
        return None


def count(v) -> int | None:
    try:
        return int(float(v)) or None
    except (TypeError, ValueError):
        return None


def kind(label: str) -> str:
    """The contract's property type from a portal's own type label."""
    t = text.norm(label)
    for k, pattern in (
        ("apartamento", r"apartamento|apto\b|cobertura|flat|kitnet|studio|duplex"),
        ("casa", r"\bcasa|sobrado|residencia"),
        ("terreno", r"terreno|\blote\b|gleba|area urbana"),
        ("rural", r"rural|fazenda|sitio|chacara"),
        ("comercial", r"comercia|\bsalas?\b|loja|predio|galpao|agencia|hotel|industria|posto"),
        ("garagem", r"vaga|garagem"),
    ):
        if re.search(pattern, t):
            return k
    return "outro"


def cep(v: str) -> str:
    m = re.search(r"\b(\d{2})\.?(\d{3})-?(\d{3})\b", v or "")
    return "".join(m.groups()) if m and m.group(1) + m.group(2) != "00000" else ""


def place(x, city: str, bairro: str) -> None:
    x.city = geo.canonical_city(city) if city else ""
    x.neighbourhood = geo.canonical_bairro(bairro) if bairro else ""


def post(client, url: str, data: dict) -> str:
    return client.post(url, data)


# Areas as written in legal descriptions: "área privativa de 976,36 m²".
_AREAS = (("area_private", r"area (?:privativa|util)"),
          ("area_total", r"area (?:total|global|construida)(?! do terreno| em uso)"),
          ("area_land", r"area (?:total )?do terreno|terreno (?:com|de)\b"))


def from_description(x) -> None:
    """Fill what a free-text legal description states outright. Nothing is inferred."""
    t = text.norm(x.description)
    for attr, label in _AREAS:
        if getattr(x, attr) is None and (m := re.search(rf"(?:{label})[^\d.;]{{0,20}}([\d.]*\d(?:,\d+)?) ?m", t)):
            v = m.group(1)
            setattr(x, attr, area(v.replace(".", "") if re.fullmatch(r"\d{1,3}(\.\d{3})+", v) else v))
    for attr, pattern in (("bedrooms", r"(\d+) ?(?:quartos?|dormitorios?|qtos?)\b"), ("suites", r"(\d+) ?suites?\b"),
                          ("parking", r"(\d+) ?vagas? (?:de |na )?garage")):
        if getattr(x, attr) is None and (m := re.search(pattern, t)):
            setattr(x, attr, count(m.group(1)))
    x.matricula = x.matricula or fields.matricula(x.description)
    x.complement = fields.unit(x.complement, x.kind, x.description)
    if x.occupancy == "desconhecido":
        x.occupancy = text.occupancy(x.description)
