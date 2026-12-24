"""Sites on the msis platform (classic ASP): Principal.asp lists cards, Leilao.asp?zz= is one auction.

The full list only pages through a form post. Open auctions come first and finished ones follow from
the oldest, so every page is read. Auctions without a date yet ("A MARCAR", "EM BREVE") are left out.
"""
import re
from datetime import date, timedelta

import httpx
from bs4 import BeautifulSoup

from .. import fields, geo, text
from ..http import Blocked, Client, Missing
from ..models import Listing
from .auctioneer import complete, is_property, kind, money_br, post
from .common import PAST_DAYS, is_closed, photos, plain

# name: (home page, auctioneer)
SITES = {
    # silasleiloeiro.lel.br and andersonleiloeiro.lel.br are one shared catalogue.
    "Silas e Anderson Leiloeiros": ("https://www.silasleiloeiro.lel.br", "Silas e Anderson"),
    "Alexandre Costa Leilões": ("https://www.alexandrecostaleiloes.com.br", "Alexandre Costa"),
    "BSP Leilões": ("https://www.bspleiloes.com.br", "Bianca Soares Pais de Carvalho"),
    "Ricardo Corrêa Leilões": ("https://www.ricardocorrealeiloes.com.br", "Ricardo Corrêa"),
    "Frederico Leilões": ("https://www.fredericoleiloes.com.br", "Frederico Krausegg"),
    "Pedro Castro Leilões": ("https://www.pedrocastroleiloes.com.br", "Pedro Castro"),
    "Brites Leiloeiro": ("https://www.britesleiloeiro.com.br", "Antonio Claudio Brites"),
    # Nothing in RJ on 24 Dec 2026, but they are RJ auctioneers and their lists can be read.
    "Ana Lúcia Leiloeira": ("https://www.analucialeiloeira.com.br", "Ana Lúcia Gomes de Sá"),
    "Tostes Leiloeiro": ("https://www.tostesleiloeiro.com.br", "Celso Tostes"),
    "Marcos Costa Leiloeiro": ("https://www.marcoscostaleiloeiro.com.br", "Marcos Costa"),
    "Octavio Vianna": ("https://www.octaviovianna.lel.br", "Octavio Vianna"),
    "Onildo Bastos": ("https://www.onildobastos.com.br", "Onildo Bastos"),
    "Leiloeira Silvani": ("https://www.leiloeirasilvani.com.br", "Silvani Lopes Dias"),
}
MAX_PAGES = 30
_DATES = re.compile(r"\d\d/\d\d/\d{4}")


def parse_list(html: str) -> list[dict]:
    cards = []
    for card in BeautifulSoup(html, "html.parser").select('[onclick^="abrirDetalhesLeilao"]'):
        cards.append({"id": re.search(r"'(\d+)'", card["onclick"]).group(1),
                      "title": plain(card.select_one(".Anuncio1_tit")),
                      "address": plain(card.select_one(".Anuncio1_descr")),
                      "type": plain(card.select_one(".Anuncio1_tipo")),
                      "dates": [text.date_time(d)[:10] for d in _DATES.findall(plain(card))]})
    return cards


def _rounds(body: str) -> list[tuple[str, float | None]]:
    """The closing time and opening bid of each round; direct sales have one "Data de Encerramento"."""
    found = re.findall(r"(?:Fechamento|Data de Encerramento):\s*(\d\d/\d\d/\d{4})\s*às\s*(\d\d:\d\d)"
                       r"\s*Lance inicial\s*(?:R\$\s*)?([\d.]+,\d{2})?", body)
    return [(text.date_time(f"{day} {hour}"), money_br(price)) for day, hour, price in found]


def gallery(fetch, base: str, block, body: str) -> list[str]:
    """The lot's full-size pictures: its page shows one thumbnail, and a window shows the rest one at a time."""
    opener = block.select_one('[onclick^="abrirModalFoto"]')
    count = re.search(r"\b(\d+) imagens\b", body)
    if not (opener and count):
        return []
    found, following = [], (re.findall(r"\d+", opener["onclick"]) or [""])[0]
    for _ in range(min(int(count[1]), 6)):
        try:
            m = re.search(r"setaFoto\('([^']+)',\s*\d+,\s*(\d+)\)", fetch(f"{base}/_ModalFoto_cod.asp?n={following}"))
        except (Blocked, Missing, httpx.HTTPError):  # the thumbnail is still there
            break
        if not m:
            break
        found.append(m[1].replace("\\", "/"))
        following = m[2]
    return photos(found, base + "/")


def parse_detail(html: str, card: dict, source: str, base: str, auctioneer: str, fetch=None) -> list[Listing]:
    soup = BeautifulSoup(html, "html.parser")
    url = f"{base}/Leilao.asp?zz={card['id']}"
    notice_id = re.search(r"abrirEdital\((\d+)\)", html.partition('onClick="abrirEdital(')[1] and
                          html[html.find('onClick="abrirEdital('):][:60])
    for junk in soup(["script", "style"]):
        junk.decompose()
    blocks = soup.select('div[id^="divLote"]')
    blocks = [b for b in blocks if re.fullmatch(r"divLote\d+", b["id"])]
    found = []
    for block in blocks:
        body = plain(block)
        head = re.search(r"Lote nº\s*(\d+).*?cód do lote\s*\S+\s*(.*?)\s*(?=ABERTO|SUSPENS|ENCERRAD|ARREMATAD|VENDID|"
                         r"CANCELAD|SUSTAD|RETIRAD|AGUARDANDO|LOTE |EM BREVE|1° Leilão|Auditório|Leilão|$)(.{0,40})", body)
        name = head.group(2) if head else ""
        title, _, address = name.partition("////")
        title, address = title.strip() or card["title"], address.strip() or card["address"]
        if len(blocks) == 1:
            title, address = card["title"], card["address"]
        if not is_property(title, address):
            continue
        x = Listing(source=source, url=url if len(blocks) == 1 else f"{url}#lote{block['id'][7:]}",
                    title=title[:200], address=address[:250], auctioneer=auctioneer)
        rounds = _rounds(body)
        if len(rounds) > 2:  # a listing holds two: the first and the last
            rounds = [rounds[0], rounds[-1]]
        described = head.group(2) if head else ""
        described = re.split(r"\s(?=VENDA DIRETA|Faça sua Proposta|\d[ªº°] Data|Data de Abertura)", described)[0][:2000]
        for number, (day, price) in enumerate(rounds, 1):
            setattr(x, f"date_{number}", day)
            setattr(x, f"price_{number}", price if price and price >= 100 else None)  # "1,00" is a placeholder
        if not rounds:
            continue
        x.closed = is_closed(head.group(3) if head else "")
        if re.search(r"venda direta", body, re.I):
            x.direct_sale, x.sale = 1, "venda_direta"
        kind_of_sale = text.norm(card["type"])
        x.modality = "extrajudicial" if "extrajudicial" in kind_of_sale else "judicial" if "judicial" in kind_of_sale else ""
        note = body.partition("Observação:")[2][:3000]
        if m := re.search(r"avalia(?:ção|d[oa])[^.]{0,40}?R\$\s*([\d.]+,\d{2})", note, re.I):
            x.appraisal = money_br(m.group(1))
        for doc in block.select('a[onclick^="abrirPDF"]'):
            if m := re.search(r"'([\w.-]+)'\s*,\s*'([\w .-]+)'", doc["onclick"]):
                if re.search(r"RGI|matr|ônus|certid", plain(doc), re.I) and not x.registry_url:
                    x.registry_url = f"{base}/Arquivos/{m.group(1)}/{m.group(2).replace(' ', '%20')}"
        if notice_id:
            x.edital_url = f"{base}/Edital.asp?na={notice_id.group(1)}"
        x.photos = photos([i.get("src", "").replace("\\", "/") for i in block.select('img[src^="Arquivos"]')], base + "/")
        if fetch and not x.closed:
            x.photos = gallery(fetch, base, block, body) or x.photos
        x.kind = kind(title, address, described)
        # The short title names the place; the address may mention landmarks elsewhere.
        x.city, x.neighbourhood = geo.locate(title)
        if not x.neighbourhood and x.city in ("", geo.RIO):
            x.city, x.neighbourhood = geo.locate(address, title)
        # `described` ends at the first "LOTE", which may be the land's own name; the block is about this lot only.
        x.matricula = fields.matricula(described) or fields.matricula(note) or fields.matricula(body)
        x.occupancy = text.occupancy(title, described, note)
        if x := complete(x, f"{described} {note}"[:3000], note):
            found.append(x)
    return found


def scrape(client: Client, source: str) -> tuple[list[Listing], int, str]:
    base, auctioneer = SITES[source]
    cutoff = (date.today() - timedelta(days=PAST_DAYS)).isoformat()
    cards: dict[str, dict] = {}
    listed = 0
    for kind in ("jd", "ex"):
        for page in range(1, MAX_PAGES + 1):
            html = post(client, f"{base}/Principal.asp?at={kind}", {"acaoDest": "N", "pag": str(page), "pesq": ""})
            batch = parse_list(html)
            listed += len(batch)
            cards.update((c["id"], c) for c in batch if c["dates"] and max(c["dates"]) >= cutoff)
            more = [int(n) for n in re.findall(r"pagina\((\d+)\)", html)]
            if not batch or not more or page >= max(more):
                break
    if not listed:
        raise RuntimeError(f"{source}: zero lots found. The site layout probably changed.")
    refused = []

    def window(url: str) -> str:
        if refused:
            raise Missing(url)
        try:
            return client.get(url)
        except Blocked:  # the pages may still be open to us; the pictures' window is not asked for again
            refused.append(url)
            raise

    found, lots, missing = [], 0, 0
    wanted = [c for c in cards.values() if is_property(c["title"], c["address"])]
    for card in wanted:
        try:
            html = client.get(f"{base}/Leilao.asp?zz={card['id']}")
        except Missing:
            missing += 1
            continue
        lots += 1
        found += parse_detail(html, card, source, base, auctioneer, window)
    if wanted and not found:
        raise RuntimeError(f"{source}: no lot page could be read. The site layout probably changed.")
    return found, lots, f"{missing} leilão(ões) fora do ar" if missing else ""


SOURCES = {name: (lambda client, name=name: scrape(client, name)) for name in SITES}
