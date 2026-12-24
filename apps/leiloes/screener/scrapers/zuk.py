"""Portal Zuk.

A search page shows 30 cards; the rest come from an ajax call that robots.txt disallows,
so we read the narrower apartment and house pages instead and warn if one is cut off.
"""
import re

from bs4 import BeautifulSoup

from .. import fields, geo, text
from ..http import Missing
from ..models import Listing
from .common import company, drop_dead_ads, finish, keep, photos

NAME = "Portal Zuk"
PAGES = [f"https://www.portalzuk.com.br/leilao-de-imoveis/u/{kind}/rj"
         for kind in ("apartamentos", "casas")]
OBSERVATIONS = r"\nObserva[çc][õo]es\n(.*?)(?:\nVisita[çc][ãa]o|\nDocumentos|\Z)"
# The seller took the property back from a borrower: Lei 9.514, never a court sale.
_FIDUCIARY_SALE = re.compile(r"art\w*\.? 30\b[^.;]{0,40}9\.?514|propriedade decorrente de aliena[çc][ãa]o fiduci[áa]ria|"
                             r"consolida[çc][ãa]o da propriedade", re.I)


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
        if m := re.search(r"([\d.]+(?:,\d+)?)\s*m²\s*(útil|privativa|construída|total|terreno)?", _text(card)):
            attr = {"útil": "area_private", "privativa": "area_private", "terreno": "area_land"}.get(m.group(2), "area_total")
            setattr(x, attr, fields.number(m.group(1)) or None)
        for row in card.select("li.card-property-price"):
            label = text.norm(_text(row.select_one(".card-property-price-label")))
            value = text.money(_text(row.select_one(".card-property-price-value")))
            when = text.date_time(_text(row.select_one(".card-property-price-data")))
            if label.startswith("2"):
                x.price_2, x.date_2 = value, when
            elif value:
                x.price_1, x.date_1 = value, when
        if partner:
            x.seller = company(partner.get("data-comitente", ""))
            if "judicial" in text.norm(partner.get("data-comitente", "")):
                x.modality = "judicial"
        else:
            x.auctioneer = "Portal Zuk"
        listings.append(x)
    total = re.search(r"<strong>(\d+)</strong><span[^>]*>\s*resultados", html)
    return listings, int(total.group(1)) if total else len(listings)


def add_detail(x: Listing, html: str) -> None:
    soup = BeautifulSoup(html, "html.parser")
    valuation = re.search(r"Valor da avalia[çc][ãa]o:(?:\s|<[^>]+>)*(R\$\s*[\d.]+,\d{2})", html)
    if valuation:
        x.appraisal = text.money(valuation.group(1))
    x.photos = photos(re.findall(r'https://imagens\.portalzuk\.com\.br/detalhe/[^"\'\s)]+?\.(?:jpe?g|webp|png)', html))
    # Link only: the documents host disallows robots, so nothing fetches it.
    for a in soup.select("a.property-documents-item[href]"):
        if text.norm(_text(a)) == "edital de venda":
            x.edital_url = a["href"]
            break
    for junk in soup(["script", "style", "svg", "nav", "header", "footer"]):
        junk.decompose()
    body = soup.get_text("\n", strip=True)
    m = re.search(r"Descri[çc][ãa]o do im[óo]vel\n(.*?)(?:\nObserva[çc][õo]es|\Z)", body, re.S)
    x.description = " ".join(m.group(1).split())[:4000] if m else ""
    stated = re.search(r"Este im[óo]vel (?:encontra-se|est[áa]) (ocupado|desocupado)", body)
    x.occupancy = (text.occupancy(f"imovel {stated.group(1)}") if stated
                   else text.occupancy(x.description))
    # Only this lot's own text: the page's menu names every way of selling.
    own = f"{x.description} {(o := re.search(OBSERVATIONS, body, re.S)) and o.group(1) or ''}"
    own = " ".join(own.split())
    if not x.modality and _FIDUCIARY_SALE.search(own) and not re.search(r"penhora|direitos (?:aquisitivos|sobre)", own, re.I):
        x.modality = "extrajudicial"
    registry = re.search(r"Matr[íi]cula do im[óo]vel:\n([^\n]+)", body)
    notes = re.search(OBSERVATIONS, body, re.S)
    payment = re.search(r"\nFormas de pagamento[^\n]*\n(.*?)(?:\nDocumentos|\Z)", body, re.S)
    flat = " ".join(body.split())
    deadline = re.search(r"Encerra em (\d\d)/(\d\d)/(\d\d) [àa]s (\d\d)h(\d\d)", flat)
    if re.search(r"ainda aceita propostas", flat):  # the auction failed and the lot is now sold by proposal
        x.direct_sale, x.date_1, x.date_2, x.price_2 = 1, "", "", None
    elif deadline and not x.date_1:
        d, m, y, h, mi = deadline.groups()
        x.date_1 = f"20{y}-{m}-{d} {h}:{mi}"
    fee = re.search(r"Valor da comiss[ãa]o\s+(?:R\$\s+)?(\d{1,2}(?:,\d)?)\s*% do valor", " ".join(body.split()))
    if fee:
        x.commission = float(fee.group(1).replace(",", "."))
    finish(x, x.title, x.description, f"Matrícula do imóvel: {registry.group(1)}" if registry else "",
           " ".join(notes.group(1).split()) if notes else "",
           " ".join(payment.group(1).split()) if payment else "")


def scrape(client) -> tuple[list[Listing], int, str]:
    listings, warnings = {}, []
    for page in PAGES:
        cards, total = parse_search(client.get(page))
        listings.update({x.url: x for x in cards})
        if total > len(cards):
            warnings.append(f"{len(cards)} de {total} resultados lidos em {page}")
    if not listings:
        raise RuntimeError(f"{NAME}: zero lots found. The site layout probably changed.")
    wanted, partners = [], []
    for x in listings.values():
        if x.url.startswith("https://www.portalzuk.com.br/"):
            try:
                add_detail(x, client.get(x.url))
            except Missing:
                continue
        else:  # a partner's lot: only the card is read
            finish(x, x.title)
        if keep(x):
            wanted.append(x)
            if not x.url.startswith("https://www.portalzuk.com.br/") and not x.closed:
                partners.append(x)
    alive, note = drop_dead_ads(client, partners)
    wanted = [x for x in wanted if x not in partners or x in alive]
    warnings += [note] if note else []
    return wanted, len(listings), "; ".join(warnings)


SOURCES = {NAME: scrape}
