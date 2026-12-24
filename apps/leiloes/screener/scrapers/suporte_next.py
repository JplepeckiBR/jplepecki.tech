"""Suporte Leilões sites on the newer front end: the auction list embeds one JSON record per card."""
import json
import re
from urllib.parse import urljoin

from .. import geo, text
from ..models import Listing
from .common import finish, is_closed, keep, photos

# name: (home page, auctioneer)
SITES = {"Gustavo Lourenço": ("https://www.gustavoleiloeiro.com.br", "Gustavo Portella Lourenço")}
PAGES = ("/leiloes", "/?aba=encerrados")  # open and finished


def cards(html: str) -> list[dict]:
    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)</script>', html, re.S)
    blob = "".join(json.loads(f'"{c}"') for c in chunks)
    decoder, found = json.JSONDecoder(), []
    for m in re.finditer(r'\{"href":"/(?:lote|leiloes)/', blob):
        record = decoder.raw_decode(blob, m.start())[0]
        if "data1" in record:
            found.append(record)
    return found


def parse(card: dict, base: str, source: str, auctioneer: str) -> Listing:
    title = (card.get("titulo") or "").strip()
    x = Listing(source=source, url=urljoin(base, card["href"]), title=title,
                address=card.get("endereco") or title, auctioneer=auctioneer)
    x.price_1, x.price_2 = card.get("valor1") or None, card.get("valor2") or None
    x.date_1 = (card.get("data1") or "")[:16].replace("T", " ")
    x.date_2 = (card.get("data2") or "")[:16].replace("T", " ")
    x.kind = text.kind(title)
    x.city, x.neighbourhood = geo.locate(x.address, title)
    x.occupancy = {"desocupado": "livre", "ocupado": "ocupado"}.get(text.norm(card.get("ocupacao") or ""), "desconhecido")
    kind_of_sale = text.norm(card.get("tipo") or "")
    x.modality = kind_of_sale if kind_of_sale in ("judicial", "extrajudicial") else ""
    x.sale = "venda_direta" if "direta" in kind_of_sale else ""
    x.case_number = card.get("processo") or ""
    x.closed = is_closed(card.get("status") or "")
    x.photos = photos([card.get("foto")])
    area = card.get("metragem") or ""
    return finish(x, title, area.replace("construída", "de área construída"), x.address)


def scrape(client, source: str) -> tuple[list[Listing], int, str]:
    base, auctioneer = SITES[source]
    records: dict[str, dict] = {}
    for page in PAGES:
        for card in cards(client.get(base + page)):
            records.setdefault(card["href"], card)
    if not records:
        raise RuntimeError(f"{source}: zero lots found. The site layout probably changed.")
    listings = [parse(c, base, source, auctioneer) for c in records.values()]
    return [x for x in listings if keep(x) and not geo.outside_state(x.address, x.title)], len(records), ""


SOURCES = {name: (lambda client, name=name: scrape(client, name)) for name in SITES}
