"""Mega Leilões: server-rendered city search plus one page per lot."""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import geo, text
from ..models import Listing

NAME = "Mega Leilões"
SEARCH = "https://www.megaleiloes.com.br/imoveis/rj"
MAX_PAGES = 30
_CLOSED = re.compile(r"encerrad|cancelad|suspens|sustad|finalizad|arrematad|vendid")


def _text(node) -> str:
    return node.get_text(" ", strip=True) if node else ""


def parse_cards(html: str) -> list[dict]:
    cards = []
    for card in BeautifulSoup(html, "html.parser").select("div[data-key] > div.card"):
        link = card.select_one("a.card-title[href]")
        if not link:
            continue
        instances = []
        for box in card.select(".card-instance-info .instance"):
            instances.append((text.money(_text(box.select_one(".card-instance-value"))),
                              text.date_time(_text(box))))
        cards.append({
            "url": urljoin(SEARCH, link["href"].split("?")[0]),
            "title": _text(link),
            "status": _text(card.select_one(".card-status")),
            "modality": text.norm(_text(card.select_one(".card-instance-title a"))),
            "price": text.money(_text(card.select_one(".card-price"))),
            "instances": instances,
        })
    return cards


def parse_detail(html: str, card: dict) -> Listing:
    soup = BeautifulSoup(html, "html.parser")
    x = Listing(source=NAME, url=card["url"], title=card["title"])
    for a in soup.select("a.btn-download[href]"):
        name = text.norm(_text(a))
        if "edital" in name:
            x.edital_url = x.edital_url or urljoin(x.url, a["href"])
        elif "matricula" in name:
            x.registry_url = x.registry_url or urljoin(x.url, a["href"])

    for junk in soup(["script", "style", "svg"]):
        junk.decompose()
    body = soup.get_text("\n", strip=True)
    m = re.search(r"\nLocaliza[çc][ãa]o\n([^\n]+)", body)
    x.address = m.group(1).strip() if m else ""
    m = re.search(r"Valor de Avalia[çc][ãa]o\s*:?\s*(R\$[^\n]+)", body)
    x.appraisal = text.money(m.group(1)) if m else None
    # The property description ends where the site's generic sales terms begin.
    m = re.search(r"\nDescri[çc][ãa]o\n(.*?)(?:\nCONDI[ÇC][ÕO]ES DE VENDA|\nDA IMPOSSIBILIDADE|\Z)",
                  body, re.S)
    x.description = " ".join(m.group(1).split()) if m else ""

    instances = card["instances"] or [(card["price"], "")]
    x.price_1, x.date_1 = instances[0]
    if len(instances) > 1:
        x.price_2, x.date_2 = instances[1]
    x.city, x.neighbourhood = geo.locate(x.address, x.title)
    x.kind = text.kind(x.title, x.description)
    x.occupancy = text.occupancy(x.title, x.description)
    if "judicial" in card["modality"]:
        x.modality = "extrajudicial" if "extra" in card["modality"] else "judicial"
    return x


def scrape(client) -> tuple[list[Listing], int]:
    cards = {}
    for page in range(1, MAX_PAGES + 1):
        html = client.get(SEARCH + (f"?pagina={page}" if page > 1 else ""))
        new = {c["url"]: c for c in parse_cards(html) if c["url"] not in cards}
        cards.update(new)
        total = re.search(r"de <b>([\d.]+)</b> itens", html)
        if not new or (total and len(cards) >= int(total.group(1).replace(".", ""))):
            break
    if not cards:
        raise RuntimeError(f"{NAME}: zero lots found. The site layout probably changed.")
    # Read every open lot: a card title does not always name the neighbourhood.
    listings = [parse_detail(client.get(c["url"]), c) for c in cards.values()
                if not _CLOSED.search(text.norm(c["status"]))]
    return listings, len(cards)
