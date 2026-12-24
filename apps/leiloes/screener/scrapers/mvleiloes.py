"""MV Leilões (maiconleiloeiro.com.br redirects there): WordPress home page lists every open lot.

Cards "Aguardando novas datas" have no auction scheduled and are left out.
"""
import re

from bs4 import BeautifulSoup

from .. import fields, geo, text
from ..http import Client, Missing
from ..models import Listing
from .auctioneer import commission_of, complete, is_property, kind, lot_text, money_br
from .common import photos, plain

BASE = "https://mvleiloes.com.br/"


def parse_list(html: str) -> list[dict]:
    cards: dict[str, dict] = {}
    for card in BeautifulSoup(html, "html.parser").select("div.e-loop-item.type-leilao_imoveis"):
        link = card.select_one('a[href*="/leilao_imoveis/"]')
        heading = card.select_one("h1, h2")
        if not link or not heading:
            continue
        category = next((c.split("-")[-1] for c in card.get("class", []) if c.startswith("category-leilao-")), "")
        body = plain(card)
        rounds = [(text.date_time(day), money_br(price)) for day, price in
                  re.findall(r"[12]ª DATA\s*(\d\d/\d\d/\d{4}\s*\d\d:\d\d)\D{0,30}?R\$\s*([\d.]+,\d{2})", body)]
        title = plain(heading)
        teaser = re.findall(r"R\$\s*[\d.]+,\d{2}(?:\s*\d{1,3}%|\s*Mínimo)?\s*(.*?)\s*PARTICIPE", body)
        neighbourhood = heading.find_next("h2")
        cards.setdefault(link["href"], {"url": link["href"], "title": title, "category": category,
                                        "neighbourhood": plain(neighbourhood), "rounds": rounds[:2],
                                        "teaser": teaser[-1] if teaser else ""})
    return list(cards.values())


def parse_detail(html: str, card: dict) -> Listing | None:
    soup = BeautifulSoup(html, "html.parser")
    links = [a.get("href", "") for a in soup.select('a[href*="/wp-content/uploads/"]')]
    for junk in soup(["script", "style"]):
        junk.decompose()
    body = plain(soup)
    notice = body.partition("O Imóvel")[2].partition("Condições de pagamento")[0] or body
    description = lot_text(notice.partition("IMÓVEL")[2] and "Imóvel" + notice.partition("IMÓVEL")[2])
    description = description or lot_text(notice)
    where = f"{card['title']} {description[:600]}"
    if re.search(r"rio grande do sul|serra ga[úu]cha|\bgramado\b|/\s*RS\b", where, re.I) or geo.outside_state(description):
        return None
    street = re.search(r"Endereço\s+(.{5,120}?)\s+O Imóvel", body)
    x = Listing(source="MV Leilões", url=card["url"], title=card["title"], address=street.group(1) if street else card["title"],
                auctioneer="Maicon e Valéria Kahn")
    rounds = card["rounds"]
    if len(rounds) == 2 and rounds[1][0] < rounds[0][0]:  # a mistyped year on the site
        rounds = [rounds[0], ("", rounds[1][1])]
    for number, (day, price) in enumerate(rounds, 1):
        setattr(x, f"date_{number}", day)
        setattr(x, f"price_{number}", price)
    x.modality = card["category"] if card["category"] in ("judicial", "extrajudicial") else ""
    x.city, x.neighbourhood = geo.locate(x.address, card["neighbourhood"])
    if card["neighbourhood"] and x.city in ("", geo.RIO) and not x.neighbourhood:
        x.city, x.neighbourhood = geo.RIO, card["neighbourhood"]
    if m := re.search(r"(?:avaliad[oa]s?[^.]{0,60}?|\bavalio\b[^$]{0,60}?|\bavalia[çc][ãa]o\s*:\s*|"
                      r"\batribuo\b[^$]{0,120}?\bo\s+valor\s+de\s+)R\$\s*([\d.]+,\d{2})", body, re.I):
        x.appraisal = money_br(m.group(1))
    x.edital_url = next((u for u in links if u.lower().endswith(".pdf")), "")
    x.photos = photos([u for u in links if re.search(r"\.(jpe?g|png|webp)$", u, re.I)])
    x.kind = kind(card["title"], description[:300])
    x.matricula = fields.matricula(description)
    x.case_number = fields.case_number(notice)
    x.occupancy = text.occupancy(card["title"], description)
    x.commission = commission_of(body)
    return complete(x, f"{card['teaser']} . {description}", notice)


def scrape(client: Client) -> tuple[list[Listing], int, str]:
    cards = parse_list(client.get(BASE))
    if not cards:
        raise RuntimeError("MV Leilões: zero lots found. The site layout probably changed.")
    lots = [c for c in cards if c["rounds"] and is_property(c["title"])]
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
        raise RuntimeError("MV Leilões: no card gave a price. The site layout probably changed.")
    return found, len(lots) - missing, ""


SOURCES = {"MV Leilões": scrape}
