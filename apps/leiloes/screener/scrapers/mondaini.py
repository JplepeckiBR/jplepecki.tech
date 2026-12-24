"""Mondaini Leilões: a showcase page of auctions (Wix) with one card and one detail page per property.

The site does not say which auctioneer runs each auction.
"""
import re
from urllib.parse import quote

from bs4 import BeautifulSoup

from .. import geo, text
from ..http import Missing
from ..models import Listing
from .auction_text import amount, drop_neighbours
from .common import finish, keep, photos

NAME = "Mondaini Leilões"
BASE = "https://www.mondainileiloes.com.br"


def parse_cards(html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    ids = dict.fromkeys(re.findall(r'\bid="comp-[^"]*__([0-9a-f]{8}-[0-9a-f-]{27})"', html))
    out = []
    for key in ids:
        parts = soup.select(f'div[id$="__{key}"]')
        ancestors = {id(p) for p in parts}
        outer = [p for p in parts if not any(id(a) in ancestors for a in p.parents)]
        body = "\n".join(p.get_text("\n", strip=True) for p in outer)
        head = re.search(r"^Leilão (.+?) - (\w\w)$", body, re.M)
        if not head:
            continue
        image = next((i["src"] for p in outer for i in p.select("img[src]") if "/32268d_" in i["src"]), "")
        out.append({"id": key, "type": head.group(1), "state": head.group(2), "text": body, "photo": image,
                    "url": f"{BASE}/{quote('detalhes-leilão')}?id={key}"})
    return out


def parse_card(card: dict, detail: str) -> Listing:
    body = card["text"]
    lines = body.split("\n")
    heading = next(i for i, line in enumerate(lines) if line.startswith("Leilão "))
    address = lines[heading + 1]
    description, sale_type = "", ""
    if detail:
        soup = BeautifulSoup(detail, "html.parser")
        for junk in soup(["script", "style", "svg", "nav", "header", "footer"]):
            junk.decompose()
        flat = soup.get_text("\n", strip=True)
        part = re.search(r"\nDescrição\n(.*?)\nTipo\n", flat, re.S)
        description = " ".join(part.group(1).split()) if part else ""
        if m := re.match(r"(Judicial|Extrajudicial)\b\s*", description):
            sale_type, description = m.group(1).lower(), description[m.end():]
    description = drop_neighbours(description)

    title = f"{card['type']} - {address}"
    x = Listing(source=NAME, url=card["url"], title=title, address=address, description=description)
    x.city, x.neighbourhood = geo.locate(address, title, description)
    if m := re.search(r"- ([^-,]+), ([^,]+?) - RJ\b", address):
        x.neighbourhood, x.city = geo.canonical_bairro(m.group(1)), geo.canonical_city(m.group(2))
    x.kind = text.kind(card["type"], description[:200])
    x.modality = sale_type
    x.occupancy = text.occupancy(description)
    for n, label in ((1, "Primeiro"), (2, "Segundo")):
        m = re.search(rf"{label} Leilão\n(\d\d/\d\d/\d{{4}})\nLance Mínimo\n(R\$[^\n]+)", body)
        if m:
            setattr(x, f"date_{n}", text.date_time(m.group(1)))
            setattr(x, f"price_{n}", amount(m.group(2)))
    if m := re.search(r"^([\d.,]+) m2$", body, re.M):
        x.area_total = float(m.group(1).replace(".", "").replace(",", ".")) or None
    if m := re.search(r"^(\d+) vaga\(s\)$", body, re.M):
        x.parking = int(m.group(1)) or None
    if m := re.search(r"^(\d+) quarto\(s\)$", body, re.M):
        x.bedrooms = int(m.group(1)) or None
    x.photos = photos([card["photo"].split("/v1/")[0]])  # the original, not the resized copy
    return finish(x, description, title)


def scrape(client) -> tuple[list[Listing], int, str]:
    cards = parse_cards(client.get(f"{BASE}/leiloes"))
    if not cards:
        raise RuntimeError(f"{NAME}: zero lots found. The site layout probably changed.")
    found, missing = [], 0
    for card in cards:
        if card["state"] != "RJ":
            continue
        try:
            detail = client.get(card["url"])
        except Missing:
            detail, missing = "", missing + 1
        x = parse_card(card, detail)
        if keep(x):
            found.append(x)
    return found, len(cards), f"{missing} página(s) de detalhe ausentes" if missing else ""


SOURCES = {NAME: scrape}
