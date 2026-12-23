"""Auctioneer sites built on the Suporte Leilões platform.

Lot pages embed the full record as `var leilao = {...}` and `var lote = {...}`.
"""
import json
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import geo, text
from ..http import Missing
from ..models import Listing

SITES = {
    "Portella Leilões": "https://www.portellaleiloes.com.br",
    "De Paula Leilões": "https://www.depaulaonline.com.br",
    "Rymer Leilões": "https://www.rymerleiloes.com.br",
    "Fabiano Ayupp": "https://www.fabianoayuppleiloeiro.com.br",
    "Rodrigo Costa": "https://rodrigocostaleiloeiro.com.br",
    "Leilões JÁ": "https://www.leiloesja.com.br",
    "Sevidanes Leiloeira": "https://www.sevidanesleiloeira.com.br",
    "Edgar Carvalho": "https://www.edgarcarvalholeiloeiro.com.br",
}
MAX_PAGES = 30
_LOT = re.compile(r'href="([^"]*/oferta/leilao/imoveis/[^"#?]+)')
_AUCTION = re.compile(r'href="([^"]*/leiloes/\d+)["#?]')
_CLOSED = re.compile(r"encerrad|cancelad|suspens|sustad|finalizad|arrematad|vendid")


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


def parse_detail(html: str, url: str, source: str) -> Listing | None:
    """Return None for a lot that is no longer open."""
    lote, leilao = _embedded(html, "lote"), _embedded(html, "leilao")
    if not lote:
        raise ValueError(f"no embedded lot record at {url}")
    if _CLOSED.search(text.norm(leilao.get("statusString", ""))):
        return None
    soup = BeautifulSoup(html, "html.parser")
    description = BeautifulSoup(lote.get("descricao") or "", "html.parser").get_text(" ", strip=True)
    title = (lote.get("titulo") or leilao.get("titulo") or "").strip()
    first_line = BeautifulSoup(lote.get("descricao") or "", "html.parser").get_text("\n", strip=True)
    address = (leilao.get("descricao") or "").strip()
    if not address or len(address) > 200:
        address = first_line.split("\n")[0][:200]
    if not re.search(r"\d", address):  # a sentence fragment, not an address
        address = title

    x = Listing(source=source, url=url, title=title, address=address, description=description)
    x.appraisal = _number(lote.get("valorAvaliacao"))
    x.price_1 = _number(lote.get("valorInicial")) or _number(lote.get("valorMinimo"))
    x.price_2 = _number(lote.get("valorInicial2"))

    body = soup.get_text("\n", strip=True)
    for attr, label in (("date_1", r"Primeiro [Ll]eil[ãa]o:?|Data do [Ll]eil[ãa]o\*?:?"),
                        ("date_2", r"Segundo [Ll]eil[ãa]o:?")):
        m = re.search(rf"(?:{label})\s*\n\s*(\d{{2}}/\d{{2}}/\d{{4}}[^\n]*)", body)
        if m:
            setattr(x, attr, text.date_time(m.group(1)))
    if leilao.get("vendaDireta"):
        x.direct_sale = 1
        x.date_1, x.date_2 = _date(leilao.get("dataLimitePropostas")) or x.date_1, ""
    elif not x.date_1:
        x.date_1 = _date(leilao.get("dataProximoLeilao"))

    for a in soup.select("a[href]"):
        if ".pdf" not in a["href"].lower():
            continue
        name = text.norm(a.get_text(" "))
        if "edital" in name and not x.edital_url:
            x.edital_url = urljoin(url, a["href"])
        elif re.search(r"\brgi\b|matricula|onus reais", name) and not x.registry_url:
            x.registry_url = urljoin(url, a["href"])

    x.city, x.neighbourhood = geo.locate(address, title, description)
    x.kind = text.kind(title, description)
    x.occupancy = text.occupancy(title, description, lote.get("observacao") or "")
    if "judicial" in leilao:
        x.modality = "judicial" if leilao["judicial"] else "extrajudicial"
    return x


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
        if x and not geo.outside_state(x.address, x.title, x.description):
            found.append(x)
    if broken == len(links):
        raise RuntimeError(f"{source}: no lot page could be read. The site layout probably changed.")
    warning = f"{broken} lote(s) ilegíveis" if broken else ""
    return found, len(links) - len(missing), warning
