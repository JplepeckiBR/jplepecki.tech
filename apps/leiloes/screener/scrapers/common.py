"""Steps every auctioneer scraper shares."""
import logging
import re
from datetime import date, timedelta
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from .. import fields, geo, legal, text
from ..http import Missing
from ..models import Listing

MAX_AD_CHECKS = 30  # ads on partners' sites opened per source and run
FEW_DEAD = 3  # more missing ads than this at one partner look like a fault of its site
PAST_DAYS = 60  # finished lots are kept this long for the "past" view
CLOSED = re.compile(r"encerrad|cancelad|suspens|sustad|finalizad|arrematad|vendid|retirad")
_PLACEHOLDER = re.compile(r"placehold|sem[-_]?(?:foto|imagem)|no[-_]?(?:image|photo|foto)|imagem[-_]?indisponivel|/[^/]*informacoes[^/]*\.(?:jpe?g|png|webp)", re.I)
_COMPANY = re.compile(r"\b(S\.?\s?/?\s?A\.?|LTDA|BANCO|BANK|SECURITIZADORA|COOPERATIVA|FUNDO|CONS[ÓO]RCIO)(?!\w)", re.I)


def plain(node_or_html) -> str:
    if isinstance(node_or_html, str):
        node_or_html = BeautifulSoup(node_or_html, "html.parser")
    return " ".join(node_or_html.get_text(" ", strip=True).split()) if node_or_html else ""


def company(name: str) -> str:
    """A seller's name only when it is clearly a company, never a person."""
    name = " ".join((name or "").split())
    return fields.seller(f"comitente: {name}") or (name if len(name) < 80 and _COMPANY.search(name) else "")


def illustrative(page: str) -> bool:
    """The page warns that its pictures may not be of this property."""
    return bool(re.search(r"\b(?:meramente|apenas|somente) ilustrativ[ao]s?\b", text.norm(page)))


def photos(urls, base: str = "") -> list[str]:
    out = [urljoin(base, u) if base else u for u in urls if u]
    return [u for u in dict.fromkeys(out)
            if u.startswith(("https://", "http://")) and not _PLACEHOLDER.search(u)
            and not re.search(r"\.pdf(?:$|\?)", u, re.I)][:6]


_STREET_WORD = (r"(?:Rua|R\.|Avenida|Av\b\.?|Estrada|Estr\.|Travessa|Trav\.|Pra[çc]a|Alameda|Rodovia|Rod\.|Largo|"
                r"Beco|Ladeira|Boulevard|Servid[ãa]o|Caminho|BR[- ]?(?=\d{3}\b)|Praia\s+d[aeo]s?\b(?=[^,;.]{3,30},?\s*(?:n[º°.]*\s*)?\d))")
_STREET = re.compile(rf"\b(?i:{_STREET_WORD})\s*(?:(?i:d[aeo]s?)\s+)?(?=[A-Z0-9À-Ü“\"'])")
# Where the address stops and the description goes on.
_ADDRESS_END = re.compile(
    r"\s*(?:\|\||;|[“”]|[,–-]?\s+(?i:trata-se|CEP|no\s+valor|localizad[oa]\s+a\s+\d|com\s+direito|lado\s+(?:direito|esquerdo)|ocasi[ãa]o|onde|esquina|"
    r"com\s+(?:a\s+|o\s+)?(?:[aá]rea|fra[çc][ãa]o|direito|correspondente|uma?\s)|com\s+tod[oa]s?|medindo|tudo\s+conforme|conforme|"
    r"em\s+que|im[óo]vel|inscri[çc][ãa]o|confrontando|e\s+(?:a\s+|o\s+)?(?:sua|seu|respectiv\w+|correspondente)|que\s|do\s+qual|a\s+saber|matr[íi]cula|registrad|"
    r"avaliad|inscrit)\b|\(\s*(?i:antiga|venda|matr))")
_ABBREVIATION = {"r", "av", "dr", "dra", "prof", "profa", "gen", "cel", "cap", "sr", "sra", "sta", "sto", "nº", "n", "alm",
                 "eng", "mal", "pres", "gov", "sen", "dep", "ver", "pe", "ten", "maj", "s", "jd", "lt", "qd", "bl", "apt",
                 "apto", "brig", "des", "min", "com", "comte", "visc", "mq", "estr", "trav", "rod", "cons", "emb", "sgt"}


def _cut_address(s: str) -> str:
    # "Rua das Cravinas (Antiga Rua 304), 13": the old name stands between the street and its number.
    s = re.sub(r"\s*\(\s*(?i:antig[ao])\b[^)]*\)", "", " ".join(s.split()))
    s = _ADDRESS_END.split(s)[0]
    if s.count("(") > s.count(")"):
        s = s[:s.rindex("(")]
    for m in re.finditer(r"\.\s+(?=[A-ZÀ-Ü(])", s):
        word = re.search(r"([\wº]*)$", s[:m.start()]).group(1).lower()
        if word not in _ABBREVIATION and len(word) != 1:
            s = s[:m.start()]
            break
    if len(s) > 150:
        s = s[:150].rsplit(",", 1)[0]
    return re.sub(r"(?:[\s,.(–-]|\bn[º°]?\.?$)+$", "", s)


_BOUNDARY = re.compile(r"(?:confronta\w*|fundos|esquina)\s+(?:com\s+|para\s+)?(?:a\s+|o\s+)?$", re.I)
_BARE_STREET = re.compile(rf"(?i:{_STREET_WORD})\s*(?:(?i:d[aeo]s?)\s*)?")


def street_address(address: str, *texts: str) -> str:
    """The property's street address, or "" when neither the address nor its description names a street."""
    found = next((_cut_address(address[m.start():]) for m in _STREET.finditer(address)
                  if not _BOUNDARY.search(address[:m.start()])), "")
    texts = [" ".join(t.split())[:3000] for t in texts]
    for t in texts if not found else ():
        m = re.search(rf"(?:(?i:situad|localizad)[oa]s?\s+(?i:à|na|no|a|em)\s+|(?i:im[óo]vel\s*:)[^.;]{{0,60}}?[-–]\s*)"
                      rf"({_STREET.pattern})", t)
        if m:
            found = _cut_address(t[m.start(1):m.start(1) + 200])
            break
    # "Fulano de Tal, Amparo, ..." with "testada para a rua Fulano de Tal" further down.
    name = address.split(",")[0].strip()
    if not found and len(name.split()) > 1:
        for t in texts:
            if m := re.search(rf"\b((?i:{_STREET_WORD}))\s+{re.escape(name)}\b", t):
                found = _cut_address(f"{m.group(1).capitalize()} {address}")
                break
    if _BARE_STREET.fullmatch(found):
        return ""
    # Only clear signs of a party: street names are full of "Doutor", "Casado" and the like.
    return found if len(found) >= 6 and not _PARTY_IN_ADDRESS.search(found) else ""


_PARTY_IN_ADDRESS = re.compile(r"\d{3}\.\d{3}\.\d{3}-\d{2}|\b(?:exequente|executad[oa]|em face|esp[óo]lio|cpf)\b| x ", re.I)


def finish(x: Listing, *texts: str) -> Listing:
    """Fill missing fields from the ad text, then strip anything that may name a person."""
    if x.city and x.city not in geo.CITIES:
        x.city = geo.canonical_city(x.city)
    fields.fill(x, *texts)
    # A flat owns no ground of its own: a large figure is the whole condominium's.
    if x.area_land and (x.area_land < 10 or (x.kind == "apartamento" and x.area_land > 1000)):
        x.area_land = None
    stated = x.address
    x.address = legal.stated_number(street_address(stated, x.title, *texts), *texts)
    if x.case_number and any(legal.suit_number(t, m.start()) for t in texts
                             for m in re.finditer(re.escape(x.case_number), t)):
        x.case_number = ""
    # A whole residential building is a home, whatever heading the list files it under.
    if x.kind == "comercial" and re.match(r"(imovel( urbano)? residencial\W+predio\b|predio residencial\b)",
                                          text.norm(x.description)):
        x.kind = "casa"
    if not x.neighbourhood and x.city:
        x.neighbourhood = geo.district(x.city, x.address or stated, stated, x.title, *(t[:2000] for t in texts))
    x.sale = x.sale or ("venda_direta" if x.direct_sale else "leilao")
    x.description = fields.public_description(x.description)
    if fields.names_people(x.title):
        x.title = " - ".join(p for p in (x.kind.title(), x.neighbourhood or x.city) if p)
    return x


def keep(x: Listing, today: date | None = None) -> bool:
    """Mark a finished lot as closed; False when it ended too long ago to show."""
    today = today or date.today()
    last = max((x.date_1[:10], x.date_2[:10]), default="")
    if last and last < today.isoformat():
        x.closed = True
    return not (x.closed and last and last < (today - timedelta(days=PAST_DAYS)).isoformat())


def is_closed(status: str) -> bool:
    return bool(CLOSED.search(text.norm(status)))


def mark_missing_ads(client, listings: list[Listing]) -> str:
    """For lots a list links to on another site: open each ad once and mark those answering "not found".

    Only 404 and 410 say so. A refusal, an error or a robots.txt rule says nothing. Many at one partner look like a
    fault of its site and mark none. A lot is left out only when a second run finds the same (export).
    """
    missing: dict[str, list[Listing]] = {}
    for x in listings[:MAX_AD_CHECKS]:
        try:
            client.get(x.url)
        except Missing:
            missing.setdefault(urlsplit(x.url).netloc, []).append(x)
        except Exception as e:  # says nothing about whether the ad is there
            logging.info("could not check %s: %s", x.url, type(e).__name__)
    notes = []
    for host, lots in missing.items():
        if len(lots) > FEW_DEAD:
            notes.append(f"{len(lots)} anúncios de {host} dão página inexistente: mantidos")
            continue
        notes.append(f"{len(lots)} anúncio(s) de {host} dão página inexistente")
        for x in lots:
            x.ad_missing = True
            logging.warning("ad not found: %s", x.url)
    return "; ".join(notes)
