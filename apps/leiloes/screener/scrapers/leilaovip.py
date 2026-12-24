"""LeilãoVip (HastaVip): the site's own search form, filtered to RJ, plus one page per lot.

The results come from a form the search page posts itself; it answers only after that page set its cookie.
"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import geo, text
from ..http import Missing
from ..models import Listing
from .common import company, finish, illustrative, is_closed, keep, photos, plain

NAME = "LeilãoVip"
BASE = "https://www.leilaovip.com.br"
MAX_PAGES = 20
_PROPERTY = re.compile(r"apartamento|casa\b|sala|loja|imovel|predio|terreno|galpao|garagem|vaga|rural|area\b|sitio|"
                       r"fazenda|chacara|comercial|lote\b|cobertura|flat|residenc|gleba|hotel|pousada")


def parse_cards(html: str) -> list[dict]:
    cards = []
    for card in BeautifulSoup(html, "html.parser").select("div.card-anuncio"):
        link = card.select_one('a[href^="/evento/anuncio/"]')
        if not link:
            continue
        local = plain(card.select_one(".anc-local")).removeprefix("Local:").strip()
        cards.append({
            "url": urljoin(BASE, link["href"]),
            "category": plain(card.select_one(".anc-type")),
            "uf": local.rsplit("-", 1)[-1].strip(),
            "retired": "anuncio-Retirado" in card.get("class", []),
        })
    return cards


def _without_label(node) -> str:
    """The text of a "<span><span>Label:</span> value</span>" box."""
    return plain(node).split(":", 1)[-1].strip() if node else ""


def parse_detail(html: str, card: dict) -> Listing:
    soup = BeautifulSoup(html, "html.parser")
    heading = soup.select_one("h1")
    facts = soup.select_one("div.an-desc")
    if not heading or not facts:
        raise ValueError(f"no lot data at {card['url']}")
    # "1º Leilão" is followed by its date and value, "Avaliação" by one value.
    rows: dict[str, list[str]] = {}
    label = ""
    for span in facts.find_all("span"):
        if "an-descitm" in span.get("class", []):
            label = text.norm(plain(span))
            rows[label] = []
        elif "an-descitm-fll" in span.get("class", []):
            rows[label].append(plain(span))
    infos = {text.norm(plain(s.select_one(".an-inflabel"))).rstrip(":"): plain(s.select_one(".an-inffill"))
             for s in soup.select("span.an-inflabel")
             for s in [s.parent] if s.select_one(".an-inffill")}

    x = Listing(source=NAME, url=card["url"], auctioneer=NAME,
                # The heading also holds "LOTE 3:" and the city, each in its own span.
                title=" ".join(" ".join(heading.find_all(string=True, recursive=False)).split()))
    category = card.get("category") or " ".join(rows.get("categoria", []))
    x.kind = "comercial" if "comercial" in text.norm(category) else text.kind(category, x.title)
    description = plain(soup.select_one("span.an-obs"))
    x.description = description

    def row(*names: str) -> tuple[str, float | None]:
        values = next((rows[n] for n in names if rows.get(n)), [])
        return (next((d for v in values if (d := text.date_time(v))), ""),
                next((m for v in values if (m := text.money(v))), None))

    x.date_1, x.price_1 = row("1º leilao", "1o leilao", "data")
    x.date_2, x.price_2 = row("2º leilao", "2o leilao")
    # An unsold lot stays open to bids: "Data" keeps the auction's day and this row says until when.
    if later := row("remanescente ate:")[0]:
        if x.date_2:
            x.date_2 = later
        else:
            x.date_1 = later
    x.price_1 = x.price_1 or row("lance inicial")[1]
    x.appraisal = row("avaliacao", "valor de avaliacao")[1]
    kind_of_event = text.norm(infos.get("tipo de leilao") or infos.get("tipo de evento") or "")
    if "venda direta" in kind_of_event:
        x.sale, x.direct_sale = "venda_direta", 1
        x.date_1, x.price_1 = row("venda direta")
    elif "judicial" in kind_of_event:
        x.modality = "extrajudicial" if "extra" in kind_of_event else "judicial"
    x.occupancy = text.occupancy(" ".join(rows.get("situacao", [])))
    if x.occupancy == "desconhecido":
        x.occupancy = text.occupancy(x.title, description)
    x.closed = card.get("retired", False) or is_closed(infos.get("status", ""))

    address = _without_label(soup.select_one("span.an-end"))
    x.address = address
    city = soup.select_one("span.an-cty")
    if city and (m := re.search(r"Cidade:\s*(.+?)\s*Estado:", plain(city))):
        x.city = geo.canonical_city(m.group(1))
    cep = re.sub(r"\D", "", plain(soup.select_one("span.cep")))
    x.cep = cep if len(cep) == 8 and cep[0] == "2" else ""  # RJ's start with 2; others are typing errors
    # "AVENIDA RUI BARBOSA, 348, FLAMENGO": the district closes the address.
    parts = [p.strip() for p in address.split(",")]
    if len(parts) > 1 and not re.search(r"\d|\b(rua|avenida|estrada|apto|apartamento|bloco|sala|loja|lote|quadra|"
                                        r"condominio|edificio|km|s/n|zona rural)\b|^rj$", text.norm(parts[-1])):
        if text.norm(parts[-1]) != text.norm(x.city):
            x.neighbourhood = geo.canonical_bairro(parts[-1])
    for span in soup.select("span.an-inf"):
        if plain(span).startswith("Comitente:"):
            x.seller = company(_without_label(span))
    for a in soup.select("a.an-document[href]"):
        name = text.norm(plain(a))
        if name.startswith("edital") and not x.edital_url:
            x.edital_url = urljoin(BASE, a["href"])
        elif name.startswith("matricula") and not x.registry_url:
            x.registry_url = urljoin(BASE, a["href"])
    # The placeholder of a lot without pictures is "produto-sem-imagem.png".
    # Signed links ("?sv=...&sig=...") expire within days and the file host refuses them to us, so they are left out.
    pictures = (i.get("src") or "" for i in soup.select("#carousel img"))
    x.photos = photos((u for u in pictures if not re.search(r"(?:\?|%3F)sv(?:=|%3D)", u, re.I)), BASE)
    x.photos_illustrative = illustrative(plain(soup))
    # The description goes first: it says which area is which, where the title only gives a figure.
    # "a área lançada no IPTU ... por conta do comprador" is about a measure, not about who pays arrears.
    finish(x, re.sub(r"(?i)\s+no IPTU\b", "", description), x.title)
    # Only the lot's own case: a description also cites the cases behind other liens.
    x.case_number = plain(soup.select_one("span.an-pro a"))
    if x.address.count(")") > x.address.count("("):
        x.address = x.address.replace(")", "", 1)
    x.address = re.sub(r"(?i)[\s,]+esq\.?$", "", x.address)  # "..., ESQ. COM RUA ..." was cut after "ESQ"
    return x


def scrape(client) -> tuple[list[Listing], int, str]:
    client.get(f"{BASE}/pesquisa", max_age_hours=0)  # sets the cookie the results need
    cards: dict[str, dict] = {}
    for page in range(1, MAX_PAGES + 1):
        query = f"pageNumber={page}&" if page > 1 else ""
        html = client.post(f"{BASE}/pesquisa?{query}handler=pesquisar",
                           {"Filtro.LocalEstadoId": "RJ", "CurrentPage": "1"})
        total = re.search(r"Foram encontrados\s*<span>\s*([\d.]+)", html)
        if page == 1 and not total:
            raise RuntimeError(f"{NAME}: no search results block. The site layout probably changed.")
        new = {c["url"]: c for c in parse_cards(html) if c["url"] not in cards}
        cards.update(new)
        if not new or (total and len(cards) >= int(total.group(1).replace(".", ""))):
            break
    if not cards and total and int(total.group(1).replace(".", "")):
        raise RuntimeError(f"{NAME}: zero lots found. The site layout probably changed.")

    wanted = [c for c in cards.values() if c["uf"] == "RJ" and _PROPERTY.search(text.norm(c["category"]))]
    listings, missing, broken = [], 0, 0
    for c in wanted:
        try:
            x = parse_detail(client.get(c["url"]), c)
        except Missing:
            missing += 1
            continue
        except ValueError:
            broken += 1
            continue
        if keep(x):
            listings.append(x)
    if wanted and broken + missing == len(wanted):
        raise RuntimeError(f"{NAME}: no lot page could be read. The site layout probably changed.")
    return listings, len(wanted) - missing, f"{broken} lote(s) ilegíveis" if broken else ""


SOURCES = {NAME: scrape}
