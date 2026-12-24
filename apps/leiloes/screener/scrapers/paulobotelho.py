"""Paulo Botelho, leiloeiro: server-rendered list at /lotes/imoveis and one page per lot.

The notice files under /frontend/documents/ are disallowed by robots.txt, so the edital link is the
site's own "/editais/..." page.
"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import fields, text
from ..http import Client, Missing
from ..models import Listing
from .auctioneer import complete, kind, lot_text, money_br
from .common import photos, plain

BASE = "https://www.paulobotelholeiloeiro.com.br"
MAX_PAGES = 30
_DATE = re.compile(r"\b(\d{2}/\d{2})/(\d{2})\s+(\d{2}:\d{2})")


def parse_list(html: str) -> list[dict]:
    cards = []
    for card in BeautifulSoup(html, "html.parser").select("div.featured-item"):
        link = card.select_one('a[href^="/leiloes/"], a[href*="/leiloes/"]')
        heading = card.select_one("h2")
        if not link or not heading:
            continue
        dates = []  # the closing time of each round: "1ª: <start> até <end>"
        for line in re.split(r"(?=[12]ª)", plain(card)):
            found = _DATE.findall(line)
            if line[:2] in ("1ª", "2ª") and found:
                day, year, hour = found[:2][-1]
                dates.append(f"20{year}-{day[3:]}-{day[:2]} {hour}")
        case = re.search(r"\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}", plain(card))
        cards.append({"url": urljoin(BASE, link["href"]), "address": plain(heading), "dates": dates,
                      "case": case.group(0) if case else ""})
    return cards


_CASE = re.compile(r"\bProc(?:esso|\.)[^0-9]{0,40}(\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4})", re.I)
_BUILT = re.compile(r"constru[ií]d[oa]s?\s+(?:um|uma)\s+(?:pr[ée]dio|casa)\s+(?:de\s+uso\s+)?residencial|"
                    r"pr[ée]dio\s+de\s+uso\s+residencial", re.I)


def _house(x: Listing, description: str, notice: str) -> None:
    """A lot with a house registered on it, or a building described room by room, is a house."""
    if x.kind in ("terreno", "outro", "comercial") and _BUILT.search(notice):
        x.kind = "casa"
        if m := re.search(r"com\s+a\s+[áa]rea\s+de\s+([\d.]+,\d+|\d+)\s*m²\s*,\s*medindo", notice, re.I):
            x.area_land = fields.number(m.group(1))
        if m := re.search(r"[áa]rea\s+constru[ií]da\s+de\s+([\d.]+,\d+|\d+)\s*m²", notice, re.I):
            x.area_total = fields.number(m.group(1))
    elif (x.kind == "comercial" and re.search(r"\bquartos\b", description, re.I) and re.search(r"\bcozinhas?\b", description, re.I)
          and not re.search(r"\b(loja|sala comercial|apartamento)\b", description, re.I)):
        x.kind = "casa"
    else:
        return
    if x.bedrooms is None:
        x.bedrooms = fields.rooms(description)[0]


# A "cobertura" in an office block reads like a flat until the court officer calls it a room.
_A_ROOM = re.compile(r"\bque a sala (?:esta|encontra-se|se encontra) (?:desocupad|ocupad|fechad|alugad|vazi)|"
                     r"\bsala \d+ ?- ?nao residencial\b")


def _is_an_office(address: str, notice: str) -> bool:
    return (not re.search(r"\b(?:apartamento|apto?|quartos?)\b", text.norm(address))
            and bool(_A_ROOM.search(text.norm(notice))))


def parse_detail(html: str, card: dict) -> Listing | None:
    soup = BeautifulSoup(html, "html.parser")
    pictures = [i.get("src", "") for i in soup.select("img") if "/frontend/images/770x350/" in i.get("src", "")]
    for junk in soup(["script", "style"]):
        junk.decompose()
    body = plain(soup)
    notice = body.partition("Edital Completo")[2] or body
    notice = notice.partition("Avaliado Em:")[0]
    description = re.split(r"\bEDITAL D[EO]\b|\bCientes\b|\bImprimir\b", notice)[0][:2000]
    description = description or lot_text(notice)
    x = Listing(source="Paulo Botelho", url=card["url"], title=card["address"], address=card["address"],
                auctioneer="Paulo Botelho", case_number=card["case"])
    # The list card rarely has the case; the notice names it beside the parties, as "Proc. ATOrd <number>".
    x.case_number = x.case_number or (m.group(1) if (m := _CASE.search(notice[:6000])) else "")
    value = lambda label: money_br(m.group(1)) if (m := re.search(label + r":\s*R\$\s*([\d.,]+)", body)) else None
    x.appraisal = value("Avaliado Em")
    x.price_1 = value("Lance Inicial")
    x.date_1 = card["dates"][0] if card["dates"] else text.date_time(body.partition("Encerramento:")[2][:40])
    if "venda-direta" in card["url"]:
        x.direct_sale, x.sale = 1, "venda_direta"
    if len(card["dates"]) > 1:  # a direct sale too can run in two rounds, the second at half
        x.date_2, x.price_2 = card["dates"][1], value("Lance Inicial para Segundo Leilão")
    x.modality = "judicial" if x.case_number else ""
    for a in soup.select('a[href^="/editais/"]'):
        if a["href"].rstrip("/").split("/")[-1] == card["url"].rstrip("/").split("/")[-1]:
            x.edital_url = urljoin(BASE, a["href"].split("?")[0])
    x.edital_url = x.edital_url or card["url"].replace("/leiloes/", "/editais/")
    x.photos = photos(pictures, BASE)
    x.kind = kind(card["address"], description[:200])
    if _is_an_office(card["address"], notice):
        x.kind = "comercial"
    x.occupancy = text.occupancy(description)
    # The seizure record's remarks ("... residem no local") come after the description ends.
    if x.occupancy == "desconhecido" and text.residence(notice) == "ocupado":
        x.occupancy = text.occupancy(description, notice)
    _house(x, description, notice)
    x.matricula = fields.matricula(description) or fields.matricula(notice[:4000])
    return complete(x, description, notice)


def scrape(client: Client) -> tuple[list[Listing], int, str]:
    cards: dict[str, dict] = {}
    for page in range(1, MAX_PAGES + 1):
        new = [c for c in parse_list(client.get(f"{BASE}/lotes/imoveis?page={page}")) if c["url"] not in cards]
        if not new:
            break
        cards.update((c["url"], c) for c in new)
    if not cards:
        raise RuntimeError("Paulo Botelho: zero lots found. The site layout probably changed.")
    found, missing = [], 0
    for url, card in cards.items():
        try:
            x = parse_detail(client.get(url), card)
        except Missing:
            missing += 1
            continue
        if x:
            found.append(x)
    if not any(x.price_1 for x in found):
        raise RuntimeError("Paulo Botelho: no lot page gave a price. The site layout probably changed.")
    return found, len(cards) - missing, ""


SOURCES = {"Paulo Botelho": scrape}
