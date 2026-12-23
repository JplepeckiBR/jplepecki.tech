"""Nakakogue Leilões: the home page lists the auctions, each auction page lists every lot.

The lot rows carry everything the site states (state, city, type, registry number, values, status),
so no lot page is fetched. Most RJ lots are Caixa's, sold through this auctioneer.

The link of each lot is the auction's list plus "#lote-N": the site's own lot page at
"detalhe-lote/<auction>/N" was showing lot N-1.
"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import geo, sfi, text
from ..http import Missing
from ..models import Listing
from .auction_text import amount
from .common import finish, is_closed, keep, plain

NAME = "Nakakogue Leilões"
BASE = "https://www.nakakogueleiloes.com.br/"
_HEAD = re.compile(r"RIO DE JANEIRO\s*-\s*CIDADE:\s*(?P<city>[^-]+?)\s*-\s*(?P<type>[^.]+)\.")
_RJ = re.compile(r"(?P<city>[^,;/–-]{3,40})\s*[/-]\s*RJ\b")
_TEST = re.compile(r"\bteste\b|simulacao")


def auctions(html: str) -> list[dict]:
    """Name, date, edital and lots page of every auction on the home page."""
    out = []
    for box in BeautifulSoup(html, "html.parser").select("ul.leiloes li"):
        title, lots = box.select_one("h2.titulo-leilao"), box.select_one("a.btn-lotes")
        if not title or not lots or _TEST.search(text.norm(plain(title))):
            continue
        edital = box.select_one("a.btn-edital")
        out.append({"name": plain(title), "url": urljoin(BASE, lots["href"].strip()),
                    "date": text.date_time(plain(box.select_one("h3.data-leilao"))),
                    "edital": urljoin(BASE, edital["href"].strip()) if edital and edital.get("href") else ""})
    return out


def parse_lots(html: str, auction: dict) -> tuple[list[Listing], int]:
    """(RJ properties, property lots read)."""
    found, read = [], 0
    for row in BeautifulSoup(html, "html.parser").select("li"):
        head, link = row.select_one("h3.titulo-lote"), row.select_one('a[href*="detalhe-lote/"]')
        if not head or not link:
            continue
        info = {}
        for span in row.select("section.meio > span"):
            label, _, value = plain(span).partition(":")
            info[text.norm(label)] = value.strip()
        if text.norm(info.get("categoria", "")) != "imoveis":
            continue
        read += 1
        title = plain(head.select_one("p") or head)
        caixa = "caixa economica" in text.norm(info.get("edital", ""))
        if m := _HEAD.search(title):
            city, type_ = m.group("city"), m.group("type")
        elif m := _RJ.search(title):
            city, type_ = m.group("city"), title
        else:
            continue
        city = geo.canonical_city(city.lower())
        number = link["href"].rsplit("/", 1)[-1]
        x = Listing(source=NAME, url=f"{auction['url']}#lote-{number}", title=title, city=city)
        x.kind = text.kind(type_)
        if caixa:
            x.title = f"{type_.strip()} - {city}/RJ"
            x.seller, x.modality = "Caixa", "extrajudicial"
        elif re.search(r"\b(vara|juizo|justica)\b", text.norm(f"{auction['name']} {info.get('edital', '')}")):
            x.modality = "judicial"
        if m := re.search(r"Matr[íi]cula:\s*([\d.]+\d)", title):
            x.matricula = m.group(1).replace(".", "")
        if m := re.search(r"Of[íi]cio:\s*(\d+)", title):
            x.cartorio = f"{m.group(1)}º Ofício"
        x.auctioneer = "Nakakogue"
        x.appraisal = amount(info.get("valor avaliado", ""))
        x.price_1 = amount(info.get("valor minimo", ""))
        x.date_1 = auction["date"]
        x.edital_url = auction["edital"]
        x.closed = is_closed(info.get("situacao", ""))
        found.append(finish(x, "" if caixa else title))
    return found, read


def complete(lots: list[Listing], rows: list) -> int:
    """Fill Caixa lots from the notice's table: the site gives no address, one round and no areas."""
    done = 0
    for x in lots:
        if x.seller == "Caixa" and (row := sfi.find(rows, x.matricula, x.url.rsplit("-", 1)[-1])):
            sfi.apply(x, row)
            done += 1
    return done


def scrape(client) -> tuple[list[Listing], int, str]:
    listed = auctions(client.get(BASE))
    found, read, missing = [], 0, 0
    notices: dict[str, list] = {}
    for auction in listed:
        try:
            lots, n = parse_lots(client.get(auction["url"]), auction)
        except Missing:
            missing += 1
            continue
        read += n
        lots = [x for x in lots if keep(x)]
        url = auction["edital"]
        if url and any(x.seller == "Caixa" for x in lots):
            if url not in notices:
                notices[url] = sfi.read(client, url)
            complete(lots, notices[url])
        found += lots
    if not read:
        raise RuntimeError(f"{NAME}: zero lots found. The site layout probably changed.")
    return found, read, f"{missing} leilão(ões) sem página" if missing else ""


SOURCES = {NAME: scrape}
