"""Schulmann Leilões (Labasoft): one card list per auction type, "detalhe.php?id=" per lot.

The court notice is inline in the lot page; it is read for facts and never exported.
"""
import re
from urllib.parse import quote, urljoin

from bs4 import BeautifulSoup

from .. import fields, text
from ..http import Client, Missing
from ..models import Listing
from .auctioneer import complete, is_property, kind, lot_text, money_br
from .common import is_closed, photos, plain

BASE = "https://schulmannleiloes.com.br/"
TYPES = ("leiloes-judiciais", "leiloes-extrajudiciais", "leiloes-online", "leiloes-presenciais",
         "alienacao-fiduciaria", "venda-direta", "proximos-leiloes")
_ROUND = re.compile(r"(\d)º Data.{0,60}?Término:\s*(\d\d/\d\d/\d{4})\s*(\d\d:\d\d)\s*A partir de\s*R\$\s*([\d.,]+)")


_MONTHS = ("janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
           "novembro", "dezembro")
_FIRST = re.compile(r"no dia (\d{1,2})[^,]{0,40}? de (\w+) de (\d{4}), das (\d\d:\d\d) horas as (\d\d:\d\d)")


def _first_date(notice: str) -> str:
    """When the first round the notice announces closes, or ""."""
    m = _FIRST.search(text.norm(notice))
    if not m or m.group(2) not in _MONTHS:
        return ""
    return f"{m.group(3)}-{_MONTHS.index(m.group(2)) + 1:02d}-{int(m.group(1)):02d} {m.group(5)}"


def parse_list(html: str) -> list[dict]:
    cards = []
    for card in BeautifulSoup(html, "html.parser").select("article.labasoft_box_thumbs"):
        link = card.select_one('a[href^="detalhe.php"]')
        if not link:
            continue
        label = plain(card.select_one(".labasoft_faixa2"))
        cards.append({"id": re.search(r"id=(\d+)", link["href"]).group(1),
                      "url": urljoin(BASE, quote(link["href"], safe="?=&/.,-")),
                      "title": plain(card.select_one(".entry-title")),
                      "address": plain(card.select_one(".labasoft_subtitulo")), "label": label})
    return cards


def parse_detail(html: str, card: dict) -> Listing | None:
    soup = BeautifulSoup(html, "html.parser")
    notice = plain(soup.select_one("#edital"))
    debts_note = plain(soup.select_one("#dividas"))
    blurb = plain(soup.select_one("article.labasoft_colspan_2"))  # direct sales have this and no notice
    registry = soup.select_one('a[href*="/upload/rgi/"]')
    pictures = [a.get("href", "") for a in soup.select("a[data-fancybox-group=fotos]")
                if re.search(r"\.(jpe?g|png|webp)$", a.get("href", ""), re.I)]
    for junk in soup(["script", "style"]):
        junk.decompose()
    body = plain(soup)
    description = lot_text(notice) or blurb[:1500]
    title, address = card["title"], card["address"]
    if text.norm(address) == text.norm(title):
        address = ""
    x = Listing(source="Schulmann Leilões", url=card["url"], title=title, address=address or title,
                auctioneer="Schulmann")
    rounds = _ROUND.findall(body)
    for number, (_, day, hour, price) in enumerate(rounds[:2], 1):
        setattr(x, f"date_{number}", text.date_time(f"{day} {hour}"))
        setattr(x, f"price_{number}", money_br(price))
    # One closing time on both rounds is the whole sale's range in the header: the notice says when round 1 is.
    if x.date_2 and x.date_1 == x.date_2:
        x.date_1 = _first_date(notice)
    if "venda direta" in text.norm(title):
        x.direct_sale, x.sale = 1, "venda_direta"
    label = text.norm(card["label"] + " " + body.partition("visualizações")[0][-200:])
    x.modality = "extrajudicial" if "extrajudicial" in label else "judicial" if "judicial" in label else ""
    if m := re.search(r"(?:avaliad[oa]s?|\bavalio\b)[^.]{0,60}?R\$\s*(?:R\$\s*)?([\d.]+,\d{2})", notice, re.I):
        x.appraisal = money_br(m.group(1))
    x.closed = is_closed(" ".join(re.findall(r"Leilão(?: Online)? (Finalizado|Suspenso|Cancelado|Encerrado)", body)))
    x.case_number = fields.case_number(notice)
    x.matricula = fields.matricula(description)
    x.photos = photos(pictures, BASE)
    x.registry_url = urljoin(BASE, registry["href"]) if registry else ""
    x.kind = kind(title, address, description[:300])
    x.occupancy = text.occupancy(title, description)
    if x.occupancy == "desconhecido" and text.residence(notice) == "ocupado":  # past where the description ends
        x.occupancy = text.occupancy(title, description, notice)
    return complete(x, description, debts_note, notice)


def scrape(client: Client) -> tuple[list[Listing], int, str]:
    cards: dict[str, dict] = {}
    for kind in TYPES:
        for card in parse_list(client.get(f"{BASE}thumbs.php?tipo={kind}")):
            cards.setdefault(card["id"], card)
    if not cards:
        raise RuntimeError("Schulmann: zero lots found. The site layout probably changed.")
    lots = [c for c in cards.values() if is_property(c["title"], c["address"])]
    found, missing = [], 0
    for card in lots:
        try:
            x = parse_detail(client.get(card["url"]), card)
        except Missing:
            missing += 1
            continue
        if x:
            found.append(x)
    if lots and not any(x.price_1 for x in found):
        raise RuntimeError("Schulmann: no lot page gave a price. The site layout probably changed.")
    return found, len(lots) - missing, ""


SOURCES = {"Schulmann Leilões": scrape}
