"""Helpers shared by the Rio auctioneer scrapers.

`post` is `Client.post` with the page cache `get` has, for public lists that only page through a form post.
"""
import hashlib
import re
import time
from urllib.parse import urlencode

from .. import fields, geo, text
from ..http import Client
from ..models import Listing
from .common import finish, keep

_PROPERTY = re.compile(r"\b(rua|avenida|av|estrada|estr|travessa|alameda|praca|rodovia|apartamento|apto?|casa|sala|"
                       r"sobreloja|sobrelojas|loja|imovel|terreno|lote|predio|sitio|fazenda|cobertura|vaga|garagem|"
                       r"gleba|sobrado|galpao|alqueires?|andar|ap|apt|conjunto \d+|edificio|hotel|box|flat|cond|condominio|mansao|residencial|m2)\b|\dm2\b")
_MOVABLE = re.compile(r"\b(veiculos?|caminhao|caminhonete|automovel|motocicleta|toyota|fiat|chevrolet|maquinas?|"
                      r"equipamentos?|(bens|bem) move(is|l)|vestuario|tanque|torno|sucata|conteiner|forno|mobiliario)\b")
# Where the description of the property starts inside a court notice.
_LOT_TEXT = re.compile(r"\b(im[óo]vel|apartamento|casa|sala|loja|pr[ée]dio|terreno|lote|[áa]rea|unidade)\b"
                       r"[^.;]{0,60}?\b(situad|localizad|designad|n[º°])", re.I)
# States the sellers write in ways `geo.outside_state` misses: "(MG)", "-ES", a leading "SC - ".
_ELSEWHERE = re.compile(r"(?:\(|/|\s-\s?)(?:BA|DF|ES|GO|MG|PR|RS|SC|SP)\b|^(?:BA|DF|ES|GO|MG|PR|RS|SC|SP)\s+-\s")
# "sito à Rua" and "sítio à Rua" mean "located at", not a country property.
_LOCATED_AT = re.compile(r"\bs[íi]ti?o\s+(?=[àaá]\s|n[ao]\s|em\s)", re.I)


def kind(*texts: str) -> str:
    return text.kind(*(_LOCATED_AT.sub("", t) for t in texts))


def post(client: Client, url: str, data: dict) -> str:
    key = f"POST {url} {urlencode(data)}"
    path = client.cache / (hashlib.sha256(key.encode()).hexdigest()[:24] + ".html")
    if path.exists() and time.time() - path.stat().st_mtime < client.max_age:
        return path.read_text(encoding="utf-8")
    page = client.post(url, data)
    path.write_text(page, encoding="utf-8")
    return page


def is_property(*texts: str) -> bool:
    """For lists that mix property with vehicles and goods."""
    t = text.norm(" ".join(texts))
    return bool(_PROPERTY.search(t)) and not _MOVABLE.search(t)


def lot_text(notice: str, limit: int = 1500) -> str:
    """The part of a court notice that describes the property, so parties and boilerplate are not read."""
    m = _LOT_TEXT.search(notice)
    return notice[m.start():m.start() + limit] if m else ""


def commission_of(notice: str) -> float | None:
    m = re.search(r"comiss[ãa]o[^%]{0,60}?\b(\d{1,2}(?:,\d+)?)\s*%|(\d{1,2}(?:,\d+)?)\s*%[^.%]{0,40}?comiss", notice, re.I)
    value = float((m.group(1) or m.group(2)).replace(",", ".")) if m else 0
    return value if 0 < value <= 10 else None


def money_br(s: str) -> float | None:
    """'360.000,00', with or without "R$"."""
    m = re.search(r"(\d[\d.]*,\d{2})", s or "")
    return float(m.group(1).replace(".", "").replace(",", ".")) or None if m else None


def complete(x: Listing, description: str = "", *notice: str) -> Listing | None:
    """Locate, classify and finish a listing; None when it is in another state or long finished.

    The property is described only by the title and `description`. The rest of a notice (registry
    history, payment rules) is read for debts and commission alone. No description is exported,
    because court notices name parties and neighbours.
    """
    if geo.outside_state(x.address, x.title) or _ELSEWHERE.search(x.title) or _ELSEWHERE.search(x.address):
        return None
    if not x.city:
        x.city, x.neighbourhood = geo.locate(x.address, x.title, description)
    if x.kind in ("", "outro"):
        x.kind = kind(x.title, x.address, description[:200])
    if x.occupancy == "desconhecido":
        x.occupancy = text.occupancy(x.title, description)
    if x.share is None and (m := re.match(r"\s*1/([2-9])\b", x.title)):
        x.share = round(100 / int(m.group(1)), 2)
    finish(x, x.title, description)
    x.cartorio = x.cartorio or fields.cartorio_beside(" . ".join(notice))
    for name, value in fields.debts(" . ".join(notice)).items():
        if getattr(x, name) in (None, ""):
            setattr(x, name, value)
    x.commission = x.commission or next((c for t in (description, *notice) if (c := commission_of(t))), None)
    return x if keep(x) else None
