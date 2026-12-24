"""Auctioneer sites on the "Leilão Pro" platform.

Auction lots come from /leilao/lotes/imoveis (paged with ?page_a=) and direct sales from
/venda-direta. A lot page gives prices, description, location and documents; the auction's
"/lotes/lista" page gives the date of each round. Court lot pages also name the parties of the
case: that section is only searched for the case number.
"""
import json
import re
from datetime import date
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import fields, geo, text
from ..http import Missing
from ..models import Listing
from .common import company, finish, is_closed, keep, photos, plain
from .degrau import without_neighbours

# name: home page
SITES = {
    "Rafael Coutinho": "https://www.rafaelcoutinho.lel.br",
    "NS Leilões": "https://www.nsleiloes.com.br",
}
MAX_PAGES = 30
_NOT_PROPERTY = re.compile(r"\b(veiculo|placa|chassi|renavam|motocicleta|caminhao|sucata|renault|fiat|volkswagen|chevrolet)\b")
_RJ = re.compile(r"(?:/|,|\s-|—)\s*RJ\b")
_ABROAD = re.compile(r"\bEUA\b|[/,]\s*(?:FL|CA)\b|Calif[óo]rnia|Orlando")


def _title(s: str) -> str:
    return re.sub(r"^\s*LOTE\s+(?:\d+|[ÚU]NICO)\s*-\s*", "", " ".join((s or "").split()), flags=re.I)


def elsewhere(title: str) -> bool:
    """True when the title alone already places the property outside Rio de Janeiro state."""
    return not _RJ.search(title) and bool(_ABROAD.search(title) or geo.outside_state(title))


def cards(html: str, base: str) -> list[tuple[str, str]]:
    """(url, full title) of each lot card on a search page."""
    soup = BeautifulSoup(html, "html.parser")
    out = {}
    for a in soup.select('.card-image a[href*="/lote_id/"], .card-image a[href*="/bem_id/"]'):
        img = a.find("img")
        out[urljoin(base, a["href"])] = _title(img.get("alt", "") if img else "")
    return list(out.items())


def discover(client, base: str) -> list[tuple[str, str]]:
    found: dict[str, str] = {}
    for page in range(1, MAX_PAGES + 1):
        html = client.get(f"{base}/leilao/lotes/imoveis" + (f"?page_a={page}" if page > 1 else ""))
        # The same page repeats the direct sales below the auction lots; those come from /venda-direta.
        new = [(u, t) for u, t in cards(html, base) if "/lote_id/" in u and u not in found]
        found.update(new)
        if not new or f'page_a={page + 1}"' not in html:
            break
    auctioned = {text.norm(t) for t in found.values()}
    direct = cards(client.get(f"{base}/venda-direta"), base)
    found.update((u, t) for u, t in direct if "/bem_id/" in u and text.norm(t) not in auctioned)
    return list(found.items())


def round_dates(html: str) -> dict[int, str]:
    """{round number: date} from an auction's lot list page."""
    soup = BeautifulSoup(html, "html.parser")
    for junk in soup(["script", "style"]):
        junk.decompose()
    out: dict[int, str] = {}
    for n, when, hour in re.findall(r"(\d)º LEILÃO\D{0,15}?(\d\d/\d\d/\d{4})\D{0,10}?(\d\d[:h]\d\d)", plain(soup)):
        out.setdefault(int(n), text.date_time(f"{when} {hour}"))
    return out


def _linked_data(soup) -> list[dict]:
    out = []
    for node in soup.select('script[type="application/ld+json"]'):
        try:
            data = json.loads(node.string or "", strict=False)
        except ValueError:
            continue
        if isinstance(data, dict):
            out += data.get("@graph") or [data]
    return out


def _money(s: str) -> float | None:
    return text.money((s or "").replace("\xa0", " "))


def live_rounds(prices: dict[int, float], dates: dict[int, str], current: float | None,
                today: str) -> list[tuple[str, float | None]]:
    """At most two (date, minimum) pairs, keeping the ones still to come.

    Some auctions list a third date with no minimum of its own: once the priced rounds are over,
    the page's current minimum is what that date asks.
    """
    rounds = [(dates.get(n, ""), prices[n]) for n in sorted(prices)]
    if current and rounds and all(d and d[:10] < today for d, _ in rounds):
        rounds += [(d, current) for n, d in sorted(dates.items()) if n > max(prices) and d[:10] >= today][:1]
    return rounds if len(rounds) <= 2 else [rounds[0], rounds[-1]]  # the first round keeps its place


def parse_detail(html: str, url: str, source: str, dates: dict[int, str],
                 today: str | None = None) -> Listing | None:
    """None when the lot is not a property in Rio de Janeiro state."""
    soup = BeautifulSoup(html, "html.parser")
    linked = _linked_data(soup)
    heading = soup.select_one(".card-lote-title, h5.card-title, meta[name=description]")
    meta = soup.select_one("meta[name=description]")
    title = _title(meta.get("content", "") if meta else plain(heading))
    body = soup.select_one("#collapseDescricao")
    if not title or not body:
        raise ValueError(f"no title or description at {url}")
    description = body.get_text("\n", strip=True)
    description = re.split(r"Em caso de dúvidas", description, flags=re.I)[0]
    # fields.py does not read the plural in "500 m² construídos".
    description = re.sub(r"(m²|m2\b)\s+constru[ií]d[ao]s\b", r"\1 de área construída", description, flags=re.I)
    if _NOT_PROPERTY.search(text.norm(f"{title} {description[:300]}")):
        return None

    values = {plain(t.find_previous_sibling(class_="info-imovel-titulo") or ""): plain(t)
              for t in soup.select(".info-imovel-valor")}
    place, _, state = values.get("Localização", "").rpartition("/")
    state = state.strip().upper()
    if state:
        if state != "RJ":
            return None
    elif elsewhere(title) or not (_RJ.search(title) or geo.locate(title, "", "")[0]):
        return None

    x = Listing(source=source, url=url, title=title, auctioneer=source, description=description)
    street = values.get("Endereço", "")
    x.address = ", ".join(p for p in (re.sub(r",?\s*s/nº$", "", street),) if p) or title
    if place.strip():
        x.city = geo.canonical_city(place.strip())
        detail = plain(soup.select_one(".info-imovel-detalhe"))
        x.neighbourhood = geo.canonical_bairro(detail) if detail and len(detail) < 60 and not re.search(r"distrito|^ed\b|edif", text.norm(detail)) else ""
    else:
        x.city, x.neighbourhood = geo.locate(title, "", description)
    # "R. Exemplo, 963 - Realengo, Rio de Janeiro - RJ, 21715-000" closes many descriptions.
    if m := re.search(r"\b((?:R\.|Rua|Av\.|Avenida|Estr\.|Estrada|Praça|Travessa|Alameda)[^\n;]{3,70}?,\s*\d+)\s*-\s*"
                      r"([^,\n-]{3,40}),\s*([^,\n-]{3,40}?)\s*-\s*RJ\b,?\s*(\d{5}-?\d{3})?", description):
        if city := geo.canonical_city(m.group(3)):
            x.address, x.city = m.group(1), city
            x.neighbourhood = geo.canonical_bairro(m.group(2).strip())
            x.cep = (m.group(4) or "").replace("-", "")
    x.kind = text.kind(title, description)
    x.occupancy = text.occupancy(title, description)
    if x.occupancy == "desconhecido" and re.search(r"im[óo]vel (?:encontra-se|está) (?:locado|alugado)", description, re.I):
        x.occupancy = "ocupado"

    prices: dict[int, float] = {}
    for card in soup.select(".card-informacoes"):
        if m := re.search(r"LANCE INICIAL (\d)º LEILÃO\s*(R\$\s*[\d.,]+)", plain(card).replace("\xa0", " ")):
            prices[int(m.group(1))] = _money(m.group(2))
    direct = "/bem_id/" in url
    if direct:
        x.direct_sale = 1
        for card in soup.select(".card-informacoes"):
            label = plain(card).replace("\xa0", " ")
            if label.startswith("VALOR"):
                x.price_1 = _money(label)
    else:
        current = _money(plain(soup.select_one(".lance-inicial-valor")))
        if not prices and current:
            prices = {1: current}
        if not dates:  # fall back to the single date the lot page shows
            when = re.search(r"Data do Leilão\D{0,15}?(\d\d/\d\d/\d{4})\D{0,10}?(\d\d)h(\d\d)", plain(soup))
            if when:
                dates = {1: text.date_time(f"{when[1]} {when[2]}:{when[3]}")}
        rounds = live_rounds(prices, dates, current, today or date.today().isoformat())
        if rounds:
            x.date_1, x.price_1 = rounds[0]
        else:
            x.date_1 = dates.get(1, "")
        if len(rounds) > 1:
            x.date_2, x.price_2 = rounds[1]

    # "Venda Direta Condicionada": the first bid at the minimum closes it, so it is no auction.
    if re.search(r"venda direta condicionada", text.norm(description)):
        x.direct_sale, x.sale = 1, "venda_direta"
    # The header's figure is kept; a text that asks another minimum calls for a check.
    stated = {_money(m) for m in re.findall(r"(?i)lance m[íi]nimo\s*:\s*(R\$\s*[\d.]+,\d\d)", description)}
    if stated and x.price_1 and not x.price_2 and all(abs(v - x.price_1) > x.price_1 * 0.01 for v in stated):
        x.flags.append("preco_divergente")

    if m := re.search(r"avalia[çc][ãa]o(?:[^\nR]{0,30}|\s*:?\s*)R\$\s*([\d.]+(?:,\d\d)?)", description, re.I):
        x.appraisal = _money(f"R$ {m.group(1)}")
    fee = soup.select_one(".lance-comissao-valor")
    fee_text = plain(fee) if fee else next((plain(c) for c in soup.select(".card-informacoes")
                                             if plain(c).startswith("COMISSÃO")), "")
    if m := re.search(r"(\d{1,2}(?:,\d+)?)\s*%", fee_text):
        x.commission = fields.number(m.group(1))

    # The court section is recognised by its labels; nothing else in it is read.
    page = BeautifulSoup(html, "html.parser")
    for junk in page(["script", "style"]):
        junk.decompose()
    if m := re.search(r"Número do Processo\s*([\d./-]{10,30})", plain(page)):
        x.case_number = fields.case_number(m.group(1))
    if re.search(r"\bextrajudicial\b|9\.514", description, re.I):
        x.modality = "extrajudicial"
    elif x.case_number or re.search(r"leil[ãa]o judicial", f"{title} {description}", re.I):
        x.modality = "judicial"
    if m := re.search(r"(?:condicionada|comitente:?|venda direta)\s+(banco \w+)", title, re.I):
        x.seller = company(m.group(1))
    attached = [text.norm(plain(d)).replace("_", " ") for d in soup.select(".documento-item")]
    if not x.modality:
        if any("penhora" in d for d in attached):  # property is only attached by a court, to be sold by it
            x.modality = "judicial"
        elif x.seller and any(d.startswith("edital vdc instituicoes financeiras") for d in attached):
            x.modality = "extrajudicial"  # a named bank selling its own stock; the file's name alone is not enough

    for doc in soup.select(".documento-item"):
        link = doc.select_one('a[href$=".pdf" i]')
        if not link:
            continue
        label = text.norm(plain(doc)).replace("_", " ")
        if "edital" in label:
            x.edital_url = x.edital_url or urljoin(url, link["href"])
        elif re.search(r"\bmat\b|matricula|\brgi\b|onus reais", label):
            x.registry_url = x.registry_url or urljoin(url, link["href"])

    pictures = re.findall(r"main:\s*'([^']+/uploads/media/default/[^']+)'", html)
    for item in linked:
        if item.get("@type") == "Product":
            image = item.get("image") or []
            pictures += [image] if isinstance(image, str) else image
    pictures += [i.get("src", "") for i in soup.select('img[src*="/media/cache/"]')]
    seen = {}
    for u in pictures:
        u = u.replace("/media/cache/thumb/", "/media/cache/big/")  # the strip under the main picture is 150 px wide
        seen.setdefault(u.rsplit("/", 1)[-1], urljoin(url, u))
    x.photos = photos(seen.values())
    offers = " ".join(str((i.get("offers") or {}).get("availability", "")) for i in linked)
    x.closed = bool(re.search(r"SoldOut|Discontinued", offers)) or is_closed(
        plain(soup.select_one(".lote-status-ribbon")))
    return without_neighbours(finish(x, title, description))


def scrape(client, source: str) -> tuple[list[Listing], int, str]:
    base = SITES[source]
    lots = discover(client, base)
    if not lots:
        raise RuntimeError(f"{source}: zero lots found. The site layout probably changed.")
    found, read, broken = [], 0, 0
    dates: dict[str, dict[int, str]] = {}
    for url, title in lots:
        if elsewhere(title):
            continue
        try:
            html = client.get(url)
            auction = {}
            if "/lote_id/" in url:
                page = url.split("/lote_id/")[0] + "/lotes/lista"
                if page not in dates:
                    dates[page] = round_dates(client.get(page))
                auction = dates[page]
            x = parse_detail(html, url, source, auction)
        except Missing:
            continue
        except ValueError:
            broken += 1
            continue
        read += 1
        if x and keep(x):
            found.append(x)
    if broken and not read:
        raise RuntimeError(f"{source}: no lot page could be read. The site layout probably changed.")
    return found, len(lots) - broken, f"{broken} lote(s) ilegíveis" if broken else ""


SOURCES = {name: (lambda client, name=name: scrape(client, name)) for name in SITES}
