"""Auctioneer sites built on the Suporte Leilões platform.

Lot pages embed the full record as `var leilao = {...}` and `var lote = {...}`.
"""
import json
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import fields, geo, text
from ..http import Missing
from ..models import Listing
from ..dedupe import now_sp, over
from .common import CLOSED as _CLOSED, finish, keep, photos

SITES = {
    "Portella Leilões": "https://www.portellaleiloes.com.br",
    "De Paula Leilões": "https://www.depaulaonline.com.br",
    "Rymer Leilões": "https://www.rymerleiloes.com.br",
    "Fabiano Ayupp": "https://www.fabianoayuppleiloeiro.com.br",
    "Rodrigo Costa": "https://rodrigocostaleiloeiro.com.br",
    "Leilões JÁ": "https://www.leiloesja.com.br",
    "Sevidanes Leiloeira": "https://www.sevidanesleiloeira.com.br",
    "Edgar Carvalho": "https://www.edgarcarvalholeiloeiro.com.br",
    "Camila Leilões": "https://www.camilaleiloes.com.br",
}
MAX_PAGES = 30
_LOT = re.compile(r'href="([^"]*/oferta/leilao/imoveis/[^"#?]+)')
_AUCTION = re.compile(r'href="([^"]*/leiloes/\d+)["#?]')


def lot_links(html: str, base: str) -> list[str]:
    return list(dict.fromkeys(urljoin(base, h) for h in _LOT.findall(html)))


def next_page(html: str, page: int) -> bool:
    return bool(re.search(rf'href="[^"]*[?&](?:amp;)?page={page + 1}\b', html))


def discover(client, base: str) -> list[str]:
    """Every property lot linked from the search pages, the agenda and each auction."""
    lots, auctions = {}, {}
    for page in range(1, MAX_PAGES + 1):
        html = client.get(f"{base}/busca" + (f"?page={page}" if page > 1 else ""))
        new = [u for u in lot_links(html, base) if u not in lots]
        lots.update(dict.fromkeys(new))
        if not new or not next_page(html, page):
            break
    for path in ("/", "/leiloes"):
        html = client.get(base + path)
        lots.update(dict.fromkeys(lot_links(html, base)))
        auctions.update(dict.fromkeys(urljoin(base, h) for h in _AUCTION.findall(html)))
    for url in auctions:
        try:
            lots.update(dict.fromkeys(lot_links(client.get(url), base)))
        except Missing:
            continue
    return list(lots)


def _embedded(html: str, name: str) -> dict:
    m = re.search(rf"var {name} = (?=\{{)", html)
    return json.JSONDecoder().raw_decode(html, m.end())[0] if m else {}


def _number(v) -> float | None:
    try:
        return float(v) or None
    except (TypeError, ValueError):
        return None


def _date(v) -> str:
    return (v or {}).get("date", "")[:16] if isinstance(v, dict) else ""


def _commission(lote: dict) -> float | None:
    for tax in lote.get("taxas") or []:
        rule = tax.get("imposto") or {}
        if "comiss" in text.norm(rule.get("nome", "")) and rule.get("tipo") == 1:  # 1 = percentage
            return _number(rule.get("valor"))
    return None


_PHASES = re.compile(r"1[ªa] fase\s+(\d\d/\d\d/\d{4})(?:\s+[àa]s\s+(\d{1,2})h(\d\d)?)?\s+2[ªa] fase\s+(\d\d/\d\d/\d{4})", re.I)
_NOT_OPEN_YET = re.compile(r"liberado para (?:habilita[çc][ãa]o de )?propostas? no dia", re.I)


def _proposal_phases(x: Listing, body: str, description: str, second: float | None) -> None:
    """A direct sale may take proposals in two phases, and some are announced before they open."""
    if _NOT_OPEN_YET.search(description) and not over(x.date_1, now_sp()):
        x.opens, x.date_1 = x.date_1[:10], ""  # the platform's date is the day proposals open, not a deadline
        return
    m = _PHASES.search(" ".join(body.split()))
    if not m:
        return
    hour = f" {int(m.group(2)):02d}:{m.group(3) or '00'}" if m.group(2) else ""
    first = text.date_time(m.group(1) + hour)
    last = text.date_time(m.group(4))
    if not first or not last:
        return
    # The record's own deadline has the hour of the second phase.
    x.date_2 = x.date_1 if x.date_1[:10] == last[:10] else last
    x.date_1 = first
    minimum, x.price_2 = x.price_1, second or x.price_1
    # The page states one minimum, today's: a finished phase has a known one only when the record keeps both.
    x.price_1 = minimum if second or not over(first, now_sp()) else None


def parse_detail(html: str, url: str, source: str) -> Listing | None:
    """None for a lot in another state."""
    lote, leilao = _embedded(html, "lote"), _embedded(html, "leilao")
    if not lote:
        raise ValueError(f"no embedded lot record at {url}")
    soup = BeautifulSoup(html, "html.parser")
    description = BeautifulSoup(lote.get("descricao") or "", "html.parser").get_text(" ", strip=True)
    title = (lote.get("titulo") or leilao.get("titulo") or "").strip()
    first_line = BeautifulSoup(lote.get("descricao") or "", "html.parser").get_text("\n", strip=True)
    address = (leilao.get("descricao") or "").strip()
    if not address or len(address) > 200:
        address = first_line.split("\n")[0][:200]
    if not re.search(r"\d", address):  # a sentence fragment, not an address
        address = title

    if geo.outside_state(address, title, description):
        return None
    x = Listing(source=source, url=url, title=title, address=address, description=description)
    x.appraisal = _number(lote.get("valorAvaliacao"))
    x.price_1 = _number(lote.get("valorInicial")) or _number(lote.get("valorMinimo"))
    x.price_2 = _number(lote.get("valorInicial2"))

    body = soup.get_text("\n", strip=True)
    proposals = re.search(r"valor\s+(?:inicial|m[íi]nimo)\s+(?:da|para\s+a?)\s*venda\s+direta\s*:?\s*R\$\s*([\d.]+(?:,\d{2})?)",
                          description, re.I)
    for attr, label in (("date_1", r"Primeiro [Ll]eil[ãa]o:?|Data do [Ll]eil[ãa]o\*?:?"),
                        ("date_2", r"Segundo [Ll]eil[ãa]o:?")):
        m = re.search(rf"(?:{label})\s*\n\s*(\d{{2}}/\d{{2}}/\d{{4}}[^\n]*)", body)
        if m:
            setattr(x, attr, text.date_time(m.group(1)))
    if leilao.get("vendaDireta"):
        x.direct_sale = 1
        x.date_1, x.date_2 = _date(leilao.get("dataLimitePropostas")) or x.date_1, ""
        if proposals:  # the minimum offer, not the valuation the record repeats
            x.price_1, x.price_2 = fields.number(proposals.group(1).rstrip(".")), None
    elif not x.date_1:
        x.date_1 = _date(leilao.get("dataProximoLeilao"))
    if leilao.get("vendaDireta"):
        _proposal_phases(x, body, description, _number(lote.get("valorInicial2")))

    for a in soup.select("a[href]"):
        if ".pdf" not in a["href"].lower():
            continue
        name = text.norm(a.get_text(" "))
        x.comprei = x.comprei or "comprei" in name  # the sale's own Comprei guide or ruling
        if "edital" in name and not x.edital_url:
            x.edital_url = urljoin(url, a["href"])
        elif re.search(r"\brgi\b|matricula|onus reais", name) and not x.registry_url:
            x.registry_url = urljoin(url, a["href"])
        elif "laudo" in name and not x.report_url:
            x.report_url = urljoin(url, a["href"])

    x.city, x.neighbourhood = geo.locate(address, title, description)
    x.kind = text.kind(title, description)
    notes = BeautifulSoup(lote.get("observacao") or "", "html.parser").get_text(" ", strip=True)
    x.occupancy = text.occupancy(title, description, notes)
    if "judicial" in leilao:
        x.modality = "judicial" if leilao["judicial"] else "extrajudicial"
    # Comprei (the federal debt office's platform) sells what a court case has seized, whatever the flag says.
    if re.search(r"comprei\.pgfn\.gov\.br", description, re.I) and re.search(r"\bpenhorad", description, re.I):
        x.modality = "judicial"
    x.closed = bool(_CLOSED.search(text.norm(leilao.get("statusString", ""))))
    x.auctioneer = (leilao.get("leiloeiro") or "").strip().title()
    x.commission = _commission(lote)
    linked = [a["href"] for a in soup.select("a[href]")] + [i.get("src", "") for i in soup.select("img")]
    pictures = [u for u in linked if re.search(r"/bens/\d+/.+\.(?:jpe?g|png|webp)", u, re.I)]
    folder = re.search(r"/bens/\d+/", pictures[0]).group(0) if pictures else ""
    x.photos = photos(u for u in pictures if folder in u)
    return finish(x, title, description, notes, address)


def scrape(client, source: str) -> tuple[list[Listing], int, str]:
    """Return (open listings in the target neighbourhoods, number of lots read)."""
    base = SITES[source]
    links = discover(client, base)
    if not links:
        raise RuntimeError(f"{source}: zero lots found. The site layout probably changed.")
    found, missing, broken = [], [], 0
    for url in links:
        try:
            x = parse_detail(client.get(url), url, source)
        except Missing:
            missing.append(url)
            continue
        except ValueError:
            broken += 1
            continue
        if x and keep(x):
            found.append(x)
    if broken == len(links):
        raise RuntimeError(f"{source}: no lot page could be read. The site layout probably changed.")
    warning = f"{broken} lote(s) ilegíveis" if broken else ""
    return found, len(links) - len(missing), warning


SOURCES = {name: (lambda client, name=name: scrape(client, name)) for name in SITES}
