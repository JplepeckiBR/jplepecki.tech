"""Biasi and Frazão, which run the same auction platform (lot pages with `h1.lot-title`).

Biasi has a state search, whose cards carry both rounds' values (the lot page shows only the current
one). Frazão's search returns its whole history, so its lots come from the sitemap.
"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import fields, geo, text
from ..http import Missing
from ..models import Listing
from .auction_text import amount, drop_neighbours, split_labels
from .common import finish, is_closed, keep, photos, plain

# name: (home page, discovery)
SITES = {
    "Biasi Leilões": ("https://www.biasileiloes.com.br", "search"),
    "Frazão Leilões": ("https://www.frazaoleiloes.com.br", "sitemap"),
}
PAGE = 48
MAX_PAGES = 20
_LOT = re.compile(r'href="(/lotes?/\d+[-/][^"#?]+)"')
_SITEMAP_LOT = re.compile(r"<loc>\s*([^<\s]+/lote/\d+-[^<\s]+-rj)\s*</loc>")
_WHEN = r"(\d\d/\d\d/\d{4})\D{1,8}(\d{1,2})h(\d\d)"


def card_prices(html: str, base: str) -> dict[str, tuple]:
    """{lot page: (first round, second round)} from the search cards."""
    out = {}
    for a in BeautifulSoup(html, "html.parser").select("a.leilao-lote[href]"):
        card = plain(a)
        rounds = dict(re.findall(r"([12])º Leilão:\s*(R\$\s*[\d.,]+)", card))
        single = re.search(r"Valor Inicial\s*-?\s*(R\$\s*[\d.,]+)", card)
        out[urljoin(base, a["href"])] = (amount(rounds.get("1", "")) or (amount(single.group(1)) if single else None),
                                         amount(rounds.get("2", "")))
    return out


def discover(client, source: str) -> dict[str, tuple]:
    """{lot page: (first price, second price) when the list states them}."""
    base, how = SITES[source]
    if how == "sitemap":
        return dict.fromkeys(_SITEMAP_LOT.findall(client.get(f"{base}/sitemap-lotes.xml")), (None, None))
    lots: dict[str, tuple] = {}
    for page in range(MAX_PAGES):
        html = client.get(f"{base}/Sale/LotListSearch?start={page * PAGE}&limit={PAGE}&uf=RJ")
        new = [u for u in (urljoin(base, h) for h in _LOT.findall(html)) if u not in lots]
        prices = card_prices(html, base)
        lots.update((u, prices.get(u, (None, None))) for u in new)
        if len(new) < PAGE:
            break
    return lots


def _when(m: re.Match) -> str:
    d, h, mi = m.groups()
    return f"{text.date_time(d)} {int(h):02d}:{mi}"


def parse_detail(html: str, url: str, source: str, prices: tuple = (None, None)) -> Listing:
    soup = BeautifulSoup(html, "html.parser")
    heading = soup.select_one("h1.lot-title")
    if not heading:
        raise ValueError(f"no lot title at {url}")
    title = plain(heading)
    pictures = [i.get("src") or i.get("data-src") or "" for i in soup.select("img.photo-lote, img.foto-leilao")]
    links = [(text.norm(plain(a)), a["href"]) for a in soup.select("a[href]")]
    status = plain(soup.select_one(".lot-status") or soup.select_one(".auction-status")
                   or soup.select_one(".big-label"))
    badge = plain(soup.select_one(".situacao-label"))
    if not badge:
        top = plain(soup.select_one(".lote-topinfo"))
        badge = m.group(1) if (m := re.search(r"Im[óo]vel (Desocupado|Ocupado)", top)) else ""
    auction = plain(soup.select_one("ol.breadcrumb"))
    subtitle = plain(soup.select_one(".lot-subtitle"))
    for junk in soup(["script", "style", "svg", "select", "nav", "header", "footer"]):
        junk.decompose()
    body = plain(soup)

    # The description box: from the section heading to the payment or files part.
    box = soup.find(lambda t: t.name == "h2" and "Descrição do lote" in t.get_text())
    if box:  # Biasi
        raw = plain(box.parent)
    else:  # Frazão
        label = soup.find(lambda t: t.name == "p" and plain(t) == "Informações sobre o Lote")
        card = label.find_next(class_="card") if label else None
        raw = plain(card)
    notice = re.split(r"Condições de [Pp]agamento|Forma de pagamento", raw)[0]
    # "R$ 277.630,00 RGI 723497" (a bid and a reference code) would otherwise read as a registry office.
    notice = re.sub(r"R\$\s*[\d.,]+(?=\s*RGI\b)", "R$", notice.removeprefix("Descrição do lote").strip())
    raw = re.sub(r"R\$\s*[\d.,]+(?=\s*RGI\b)", "R$", raw)
    description = drop_neighbours(split_labels(notice))

    x = Listing(source=source, url=url, title=title, description=description)
    street = subtitle.removeprefix(title).strip(" .")
    street = re.split(r"\.?\s*Lance m[íi]nimo|\.\.\.|…", street)[0].strip(" .")
    x.address = street or title
    x.city, x.neighbourhood = geo.locate(x.address, title, description)
    # Both sites end the title with "City/UF" or "City UF", and the address with "Bairro, City/RJ".
    # A district can share a town's name ("Casa em Areal - Araruama/RJ"), so the last one counts.
    named = geo._CIDADE_RE.findall(text.norm(title).replace("joao do meriti", "joao de meriti"))
    if named and re.search(r"\bRJ\s*$", title):
        x.city = geo._CIDADES[named[-1]]
    parts = [p.strip() for p in x.address.split(",")]
    at = next((i for i, p in enumerate(parts) if text.norm(p.split("/")[0]) == text.norm(x.city)), 0)
    before = parts[at - 1] if at > 1 and not parts[at - 1].isdigit() else ""
    if not before and (m := re.search(r"RIO DE JANEIRO/RJ\s*-\s*([^-]{3,40}?)\s*-", raw)) and x.city == geo.RIO:
        before = m.group(1)
    before = re.sub(r"(?i)^bairro\s+", "", before)
    not_one = r"\d|\b(rua|avenida|estrada|travessa|apto|apartamento|casa|bloco|loja|quadra|lote)\b"
    if before and not re.search(not_one, text.norm(before)):
        x.neighbourhood = geo.canonical_bairro(before.lower())
    elif text.norm(x.neighbourhood).startswith("bairro "):
        x.neighbourhood = x.neighbourhood[7:]
    x.kind = text.kind(title, description[:200])
    x.auctioneer = source.split()[0]

    dates = [_when(m) for m in re.finditer(r"\d[º°]\s*Leilão\s+dia\s+" + _WHEN, body)]
    if not dates:
        dates = [_when(m) for m in re.finditer(r"(?:Leilão|Data):\s*" + _WHEN, body)][:1]
    x.date_1 = dates[0] if dates else ""
    x.date_2 = dates[1] if len(dates) > 1 else ""
    first = re.search(r"Lance [Ii]nicial\s*[-:]\s*(R\$\s*[\d.,]+)", body)
    x.price_1 = amount(first.group(1)) if first else None
    x.price_1 = prices[0] or x.price_1
    x.price_2 = prices[1] if x.date_2 else None
    if m := re.search(r"Avaliação\s*:?\s*(R\$\s*[\d.,]+)", raw):
        x.appraisal = amount(m.group(1))
    x.occupancy = text.occupancy(badge, f"imovel {badge}" if badge else "", description)
    x.closed = is_closed(status)
    flat = text.norm(f"{auction} {raw}")
    if re.search(r"alienacao fiduciaria|9\.?514|fiduciari", flat):
        x.modality = "extrajudicial"
    elif re.search(r"\bvara\b|leilao judicial|\bprocesso n", flat):
        x.modality = "judicial"
    bank = re.search(r"(?:Financiamento direto com [oa]|Vendedor:?)\s+(Banco \w+|\w+)", raw)
    x.seller = fields.seller(f"comitente: {bank.group(1) if bank else ''} {auction}")
    if m := re.search(r"(?:Matr[íi]cula|matriculad[oa] sob(?: o)?)\s*(?:n[º°]\.?|:)?\s*([\d.]+\d)", raw):
        x.matricula = m.group(1).replace(".", "")
    for label, href in links:
        if ".pdf" not in href.lower():
            continue
        if label.startswith("edital") and not x.edital_url:
            x.edital_url = urljoin(url, href)
        elif re.search(r"matricula|\brgi\b", label) and not x.registry_url:
            x.registry_url = urljoin(url, href)
    x.photos = photos(pictures)
    return finish(x, title, description, drop_neighbours(split_labels(raw)))


def scrape(client, source: str) -> tuple[list[Listing], int, str]:
    links = discover(client, source)
    if not links:
        raise RuntimeError(f"{source}: zero lots found. The site layout probably changed.")
    found, missing, broken = [], 0, 0
    for url in links:
        try:
            x = parse_detail(client.get(url), url, source, links[url])
        except Missing:
            missing += 1
            continue
        except ValueError:
            broken += 1
            continue
        if keep(x) and not geo.outside_state(x.address, x.title):
            found.append(x)
    if broken + missing == len(links):
        raise RuntimeError(f"{source}: no lot page could be read. The site layout probably changed.")
    return found, len(links) - missing, f"{broken} lote(s) ilegíveis" if broken else ""


SOURCES = {name: (lambda client, name=name: scrape(client, name)) for name in SITES}
