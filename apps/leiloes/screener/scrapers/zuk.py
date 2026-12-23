"""Portal Zuk.

A search page shows 30 cards; the rest come from an ajax call that robots.txt disallows,
so we read the narrower apartment and house pages instead and warn if one is cut off.
"""
import re

from bs4 import BeautifulSoup

from .. import geo, text
from ..models import Listing

NAME = "Portal Zuk"
PAGES = [f"https://www.portalzuk.com.br/leilao-de-imoveis/u/{kind}/rj"
         for kind in ("apartamentos", "casas")]


def _text(node) -> str:
    return " ".join(node.get_text(" ", strip=True).split()) if node else ""


def parse_search(html: str) -> tuple[list[Listing], int]:
    """Return (cards, number of results the page says exist)."""
    soup = BeautifulSoup(html, "html.parser")
    listings = []
    for card in soup.select("div.card-property"):
        own = card.select_one('a[href*="/imovel/"]')
        partner = card.select_one("a[data-url-externa]")
        url = own["href"] if own else partner["data-url-externa"] if partner else ""
        spans = card.select("address.card-property-address span")
        if not url or len(spans) < 2:
            continue
        city, _, district = _text(spans[0]).partition(" - ")
        street = _text(spans[1])
        kind = _text(card.select_one(".card-property-price-lote"))
        x = Listing(source=NAME, url=url, title=f"{kind} - {district}", address=f"{street}, {district}")
        x.city = geo.canonical_city(city.split("/")[0])
        x.neighbourhood = geo.canonical_bairro(district) if district else ""
        x.kind = text.kind(kind)
        for row in card.select("li.card-property-price"):
            label = text.norm(_text(row.select_one(".card-property-price-label")))
            value = text.money(_text(row.select_one(".card-property-price-value")))
            when = text.date_time(_text(row.select_one(".card-property-price-data")))
            if label.startswith("2"):
                x.price_2, x.date_2 = value, when
            elif value:
                x.price_1, x.date_1 = value, when
        if partner and "judicial" in text.norm(partner.get("data-comitente", "")):
            x.modality = "judicial"
        listings.append(x)
    total = re.search(r"<strong>(\d+)</strong><span[^>]*>\s*resultados", html)
    return listings, int(total.group(1)) if total else len(listings)


def add_detail(x: Listing, html: str) -> None:
    soup = BeautifulSoup(html, "html.parser")
    for junk in soup(["script", "style", "svg", "nav", "header", "footer"]):
        junk.decompose()
    body = soup.get_text("\n", strip=True)
    m = re.search(r"Descri[çc][ãa]o do im[óo]vel\n(.*?)(?:\nObserva[çc][õo]es|\Z)", body, re.S)
    x.description = " ".join(m.group(1).split())[:4000] if m else ""
    stated = re.search(r"Este im[óo]vel (?:encontra-se|est[áa]) (ocupado|desocupado)", body)
    x.occupancy = (text.occupancy(f"imovel {stated.group(1)}") if stated
                   else text.occupancy(x.description))


def scrape(client) -> tuple[list[Listing], int, str]:
    listings, warnings = {}, []
    for page in PAGES:
        cards, total = parse_search(client.get(page))
        listings.update({x.url: x for x in cards})
        if total > len(cards):
            warnings.append(f"{len(cards)} de {total} resultados lidos em {page}")
    if not listings:
        raise RuntimeError(f"{NAME}: zero lots found. The site layout probably changed.")
    wanted = list(listings.values())
    for x in wanted:
        if x.url.startswith("https://www.portalzuk.com.br/"):
            add_detail(x, client.get(x.url))
    return wanted, len(listings), "; ".join(warnings)
