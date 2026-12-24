"""Mega Leilões: server-rendered city search plus one page per lot."""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import geo, text
from ..http import Missing
from ..models import Listing
from .. import fields
from .common import company, finish, is_closed, keep, photos

NAME = "Mega Leilões"
SEARCH = "https://www.megaleiloes.com.br/imoveis/rj"
MAX_PAGES = 30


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

    x.photos = photos(a.get("data-mfp-src") or a.get("href") for a in soup.select(
        '[data-mfp-src*="/batches/"], a[href*="/batches/"]'))
    if not x.photos:
        x.photos = photos(i.get("data-src") or i.get("src") for i in soup.select('img[src*="/batches/"], img[data-src*="/batches/"]'))
    for junk in soup(["script", "style", "svg"]):
        junk.decompose()
    body = soup.get_text("\n", strip=True)
    m = re.search(r"\nLocaliza[çc][ãa]o\n([^\n]+)", body)
    x.address = m.group(1).strip() if m else ""
    m = re.search(r"Valor de Avalia[çc][ãa]o\s*:?\s*(R\$[^\n]+)", body)
    x.appraisal = text.money(m.group(1)) if m else None
    # The property description ends where the site's generic sales terms begin.
    # The lot's own tab only: the rest of the page talks about occupied and vacant lots in general.
    tab = soup.select_one("#tab-description")
    own = tab.get_text("\n", strip=True) if tab else ""
    own = re.split(r"\n\s*(?:CONDI[ÇC][ÕO]ES DE VENDA|DA IMPOSSIBILIDADE|Para im[óo]veis DESOCUPADOS|"
                   r"(?:[A-Z]\.\s*)?(?:\d\.\s*)?Posse dos Im[óo]veis)", own, flags=re.I)[0]
    x.description = " ".join(own.split())[:6000]
    # Who pays what is owed is under the lot's sale terms, a tab of its own.
    terms = next((m for t in (tab, soup.select_one("#tab-contract")) if t
                  and (m := re.search(r"DOS D[ÉE]BITOS:?\s*(.{0,900})", " ".join(t.get_text(" ").split())))), None)

    instances = card["instances"] or [(card["price"], "")]
    # A lot offered for direct sale shows only a reference value.
    reference = re.search(r"Valor de Refer[êe]ncia\s*:?\s*(R\$[^\n]+)", body)
    x.price_1, x.date_1 = instances[0]
    if len(instances) > 1:
        x.price_2, x.date_2 = instances[1]
    if not x.price_1 and reference:
        x.price_1, x.direct_sale, x.date_1 = text.money(reference.group(1)), 1, ""
    x.city, x.neighbourhood = geo.locate(x.address, x.title)
    x.kind = text.kind(x.title, x.description)
    x.occupancy = text.occupancy(x.title, x.description)
    if "judicial" in card["modality"]:
        x.modality = "extrajudicial" if "extra" in card["modality"] else "judicial"

    def labelled(label: str) -> str:
        m = re.search(rf"\n{label}\n([^\n]+)", body)
        return m.group(1).strip() if m else ""

    x.auctioneer = labelled("Leiloeiro")
    x.seller = company(labelled("Comitente"))
    x.parking = int(labelled("Vagas")) or None if labelled("Vagas").isdigit() else None
    x.commission = fields.commission(body)
    x.closed = is_closed(card["status"])
    x.case_number = fields.case_number(labelled("Processo"))  # the sale's own field, not a case named in the text
    finish(x, x.title, x.description)
    for name, value in (fields.debts(terms.group(1)) if terms else {}).items():
        if getattr(x, name) in (None, ""):
            setattr(x, name, value)
    return x


def scrape(client) -> tuple[list[Listing], int, str]:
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
    # Read every lot: a card title does not always name the neighbourhood.
    listings, missing = [], 0
    for c in cards.values():
        try:
            x = parse_detail(client.get(c["url"]), c)
        except Missing:
            missing += 1
            continue
        if keep(x):
            listings.append(x)
    return listings, len(cards) - missing, ""


SOURCES = {NAME: scrape}
