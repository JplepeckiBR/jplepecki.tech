"""Grupo Lance (lancejudicial.com.br redirects here): state listing cards plus the lot pages.

Dates, values and status come from the card; address, description, registry and edital from the lot
page. The lot page also names the parties of the court case, which are never read.
"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import fields, geo, text
from ..http import Missing
from ..models import Listing
from .auction_text import amount, drop_neighbours
from .common import finish, is_closed, keep, photos, plain

NAME = "Grupo Lance"
BASE = "https://www.grupolance.com.br"
MAX_PAGES = 20
_KINDS = {"apartamentos": "apartamento", "casas": "casa", "terrenos-e-lotes": "terreno",
          "imoveis-rurais": "rural", "glebas": "rural", "vagas-de-garagem": "garagem",
          "imoveis-comerciais": "comercial", "imoveis-industriais": "comercial", "galpoes": "comercial",
          "predios": "comercial", "hoteis": "comercial", "hospitais": "comercial"}


def parse_cards(html: str) -> list[dict]:
    out = []
    for card in BeautifulSoup(html, "html.parser").select("div.card-item[data-key]"):
        link = card.select_one("a.card-title")
        if not link or "/imoveis/" not in link["href"]:
            continue
        rounds = []
        for row in card.select(".card-date-row"):
            items = [plain(li) for li in row.select("li")]
            dates = [d for d in map(text.date_time, items) if d]
            value = next((v for v in map(amount, items) if v), None)
            # A card row reads "1ª Praça <opening> <closing>"; the lot page confirms it: "Início do leilão /
            # alienação: <opening>", "Encerramento 1ª praça <closing>", "Encerramento 2ª Praça <closing>".
            if dates:
                rounds.append((dates[-1], value, dates[0] if len(dates) > 1 else ""))
        image = card.select_one("a.card-image")
        picture = re.search(r"url\(([^)]+)\)", image.get("style", "") if image else "")
        out.append({"url": urljoin(BASE, link["href"]), "title": plain(link), "rounds": rounds,
                    "status": plain(card.select_one(".card-status")),
                    "price": amount(plain(card.select_one(".card-price"))),
                    "locality": plain(card.select_one(".card-locality")),
                    "type": plain(card.select_one(".card-info a")),
                    "photo": urljoin(BASE, picture.group(1).strip("'\"")) if picture else ""})
    return out


def parse_detail(html: str, card: dict) -> Listing:
    soup = BeautifulSoup(html, "html.parser")
    heading = soup.find(lambda t: t.name == "h2" and "Descrição do lote" in t.get_text())
    box = heading.find_next_sibling("div") if heading else None
    if not box:
        raise ValueError(f"no description at {card['url']}")
    raw = " ".join(box.get_text(" ", strip=True).split())
    part = re.search(r"DESCRIÇÃO DO BEM\s*(.*?)\s*(?:CONDIÇÕES GERAIS|$)", raw)
    description = drop_neighbours(part.group(1) if part else raw)
    place = soup.find(lambda t: t.name == "h2" and plain(t) == "Localização")
    place = plain(place.find_next_sibling("div")) if place else ""

    x = Listing(source=NAME, url=card["url"], title=card["title"], description=description)
    city, _, state = card["locality"].rpartition(",")
    x.city = geo.canonical_city(city.strip().lower()) if state.strip() == "RJ" else ""
    x.address = place or card["title"]
    # "Apartamento, 100m², 4 quartos, Tijuca, Rio de Janeiro/RJ"
    pieces = [p.strip() for p in card["title"].split(",")]
    if len(pieces) > 2 and not re.search(r"\d", pieces[-2]):
        x.neighbourhood = geo.canonical_bairro(pieces[-2])
        if re.match(r"(cond\b|cond\.|margens|prox|proximo|rod\b|rod\.|av\b|av\.)", text.norm(x.neighbourhood)):
            x.neighbourhood = ""
    else:
        x.neighbourhood = geo.locate(x.address, card["title"])[1]
    x.kind = _KINDS.get(card["url"].split("/imoveis/")[1].split("/")[0]) or text.kind(card["title"])
    x.modality = card["type"].lower() if card["type"].lower() in ("judicial", "extrajudicial") else ""
    x.auctioneer = "Grupo Lance"
    x.occupancy = text.occupancy(description)
    # Titles abbreviate "A.T." (the land) and "A.C." or "A.U." (what is built).
    for label, attr in ((r"A\.\s?T\.", "area_land"), (r"A\.\s?[CU]\.", "area_total")):
        if m := re.search(label + r":?\s*([\d.]+(?:,\d+)?)\s*m²", card["title"]):
            setattr(x, attr, fields.number(m.group(1)))
    rounds = card["rounds"]
    if rounds:
        x.date_1, x.price_1, x.start_1 = rounds[0]
    if len(rounds) > 1:
        x.date_2, x.price_2, x.start_2 = rounds[-1]
    x.price_1 = x.price_1 or card["price"]
    x.closed = is_closed(card["status"])
    if m := re.search(r"matr[íi]cula(?:d[oa])?\s*(?:sob\s+)?(?:o\s+)?(?:n[º°.]+\s*)?([\d.]+\d)", description, re.I):
        x.matricula = m.group(1).replace(".", "")
    for box in soup.select(".product-detail"):
        if m := re.search(r"Valor de avalia[çc][ãa]o\s*R\$\s*([\d.]+,\d{2})", plain(box), re.I):
            x.appraisal = amount(f"R$ {m.group(1)}")
            break
    extra = plain(soup.select_one(".additional-info"))
    if m := re.search(r"Processo\s+([\d.-]{15,30})", extra):
        x.case_number = m.group(1)
    if m := re.search(r"Comissão do Leiloeiro:?\s*\(\s*(\d{1,2}(?:,\d+)?)\s*%", plain(soup)):
        x.commission = float(m.group(1).replace(",", "."))
    for a in soup.select("a[href]"):
        href = a["href"]
        if ".pdf" in href and "batches" in href:
            label = text.norm(plain(a))
            if label.startswith("edital") and not x.edital_url:
                x.edital_url = urljoin(BASE, href)
            elif label.startswith("matricula") and not x.registry_url:
                x.registry_url = urljoin(BASE, href)
    batch = card["url"].rsplit("-", 1)[-1]
    images = [urljoin(BASE, i["src"]) for i in soup.select("img[src]") if f"/{batch}/" in i["src"]]
    x.photos = photos([card["photo"], *images])
    finish(x, description, card["title"], drop_neighbours(raw))
    # The sale conditions after the lot's own text are the same on every page: a clearance there says nothing
    # about this lot. A burden on the buyer is kept, which is the safer reading.
    about_lot = fields.debts(description)
    # A lot sold on the federal Comprei platform is sold on its terms, which the page quotes as such.
    comprei = "comprei.pgfn.gov.br/anuncio" in raw and fields.comprei_cleared(raw)
    for name in ("debt_iptu", "debt_condo"):
        if getattr(x, name) == "vendedor" and about_lot.get(name) != "vendedor" and not comprei:
            setattr(x, name, about_lot.get(name, ""))
    if x.area_land and x.area_total == x.area_land and not re.search(r"A\.\s?[CU]\.", card["title"]):
        x.area_total = None  # the same "A.T." figure read twice
    return x


def scrape(client) -> tuple[list[Listing], int, str]:
    cards: dict[str, dict] = {}
    for page in range(1, MAX_PAGES + 1):
        html = client.get(f"{BASE}/imoveis/rj" + (f"?page={page}" if page > 1 else ""))
        new = [c for c in parse_cards(html) if c["url"] not in cards]
        cards.update((c["url"], c) for c in new)
        if not new or not re.search(rf"[?&](?:amp;)?page={page + 1}\b", html):
            break
    if not cards:
        raise RuntimeError(f"{NAME}: zero lots found. The site layout probably changed.")
    found, missing, broken = [], 0, 0
    for url, card in cards.items():
        try:
            x = parse_detail(client.get(url), card)
        except Missing:
            missing += 1
            continue
        except ValueError:
            broken += 1
            continue
        # The state page also lists lots of courts in RJ whose property is elsewhere.
        if keep(x) and not geo.outside_state(x.title):
            found.append(x)
    if broken + missing == len(cards):
        raise RuntimeError(f"{NAME}: no lot page could be read. The site layout probably changed.")
    return found, len(cards) - missing, f"{broken} lote(s) ilegíveis" if broken else ""


SOURCES = {NAME: scrape}
