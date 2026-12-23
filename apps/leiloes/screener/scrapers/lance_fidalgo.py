"""Lance no Leilão and Fidalgo Leilões, which run the same PHP platform.

`pesquisa.php?uf=RJ` lists the state's lots. Court lot pages also name the parties elsewhere on the
page; only the description, address and sale boxes are read.
"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import geo, text
from ..http import Missing
from ..models import Listing
from .auction_text import amount, drop_neighbours
from .common import finish, is_closed, keep, photos, plain

SITES = {
    "Lance no Leilão": "https://www.lancenoleilao.com.br",
    "Fidalgo Leilões": "https://www.fidalgoleiloes.com.br",
}
MAX_PAGES = 30
_LOT = re.compile(r"(lote(?:VendaDireta)?\.php\?idLote=\d+)")


def discover(client, base: str) -> dict[str, str]:
    """{lot page: status shown on its search card}."""
    lots: dict[str, str] = {}
    for page in range(1, MAX_PAGES + 1):
        url = f"{base}/pesquisa.php?classificacao=&uf=RJ&cidade=&bairro=" + (f"&pagina={page}" if page > 1 else "")
        html = client.get(url)
        new = False
        for card in BeautifulSoup(html, "html.parser").select("div.lotePadrao"):
            m = _LOT.search(str(card))
            if m and (link := f"{base}/{m.group(1)}") not in lots:
                lots[link] = plain(card.select_one('div[id^="st"]'))
                new = True
        if not new or f"pesquisaPaginar({page + 1})" not in html:
            break
    return lots


def _box(soup, label: str) -> str:
    head = soup.find(lambda t: t.name == "span" and plain(t) == label)
    return plain(head.find_next_sibling("div")) if head else ""


def parse_detail(html: str, url: str, source: str, status: str = "") -> Listing | None:
    """None when the lot is not a property in RJ."""
    soup = BeautifulSoup(html, "html.parser")
    mapped = soup.select_one('a[href*="maps.google.com/maps?q="]')
    mapped = plain(mapped)
    pictures = [urljoin(url, i["src"]) for i in soup.select('img[src*="sishp/leilao/"]')
                if "snapshot" not in i["src"]]
    for junk in soup(["script", "style", "svg", "nav", "header", "footer"]):
        junk.decompose()
    body = soup.get_text("\n", strip=True)
    raw = _box(soup, "Descrição do lote") or plain(soup.select_one(".lote-detalhe-descricao"))
    if not raw:
        raise ValueError(f"no description at {url}")
    head = re.search(r"\bID\d+\s+([^()]{3,60}?)\s*\((\w\w)\)", raw)
    if head and head.group(2) != "RJ":
        return None
    notice = re.sub(r"^.*?Descrição legal:\s*", "", raw)
    description = drop_neighbours(notice)
    kind = text.kind(description[:250])
    if re.search(r"Residencial\b.{0,40}\bPr[ée]dio\b.{0,30}\bcasa\b", notice[:250]):
        kind = "casa"
    if kind == "outro" and re.search(r"\bvaga de garagem\b", description[:250], re.I):
        kind = "garagem"
    if kind == "outro" and not re.search(r"\bim[óo]vel\b", description[:250], re.I):
        return None
    place = re.search(r"Local do\(s\) bem\(ns\):\s*\n([^\n]+)", body)
    address = mapped or (place.group(1) if place else "")

    city, neighbourhood = geo.locate(address, description)
    if head:
        city = geo.canonical_city(head.group(1).lower())
    bairro = re.search(r"- ([^-]+?) - [^-/]+/RJ\s*$", address)
    if bairro:
        neighbourhood = geo.canonical_bairro(bairro.group(1))
    where = ", ".join(p for p in (neighbourhood, city) if p)
    title = f"{kind.title()} - {where}" if where else kind.title()
    x = Listing(source=source, url=url, title=title, description=description, address=address or title,
                city=city, neighbourhood=neighbourhood, kind=kind)
    x.auctioneer = source
    if m := re.search(r"\nTipo:\n(Judicial|Extrajudicial)\b", body) or re.search(r"\n(Judicial|Extrajudicial)\n", body):
        x.modality = m.group(1).lower()
    if "loteVendaDireta" in url:
        x.direct_sale, x.sale = 1, "venda_direta"
        x.price_1 = amount(m.group(1)) if (m := re.search(r"Valor para proposta\s*\n\s*(R\$[^\n]+)", body)) else None
    else:
        rounds = [text.date_time(d) for d in re.findall(r"\d[ªa] Praça:\s*([^\n]+)", body)]
        x.date_1 = rounds[0] if rounds else ""
        x.date_2 = rounds[1] if len(rounds) > 1 else ""
        if m := re.search(r"Lance inicial:\s*(R\$\s*[\d.,]+)", body, re.I):
            x.price_1 = amount(m.group(1))
    if m := re.search(r"VALOR D[EA] AVALIAÇÃO:?\s*(R\$\s*[\d.,]+)", body, re.I):
        x.appraisal = amount(m.group(1))
    condition = re.search(r"Condições:\s*(Desocupado|Ocupado)\b", body)
    x.occupancy = text.occupancy(f"imovel {condition.group(1)}" if condition else "", description)
    x.closed = is_closed(status)
    if m := re.search(r"matr[íi]cula\s*(?:sob\s+)?(?:o\s+)?n[º°]\s*([\d.]+\d)", description, re.I):
        x.matricula = m.group(1).replace(".", "")
    x.photos = photos(pictures)
    return finish(x, description)


def scrape(client, source: str) -> tuple[list[Listing], int, str]:
    base = SITES[source]
    links = discover(client, base)
    if not links:
        # No RJ lot is a normal answer, but only while the site itself still lists lots.
        if not re.search(r"leilao\.php(?:\?|%3F)idLeilao", client.get(base + "/")):
            raise RuntimeError(f"{source}: zero auctions found. The site layout probably changed.")
        return [], 0, "nenhum lote no RJ"
    found, missing, broken = [], 0, 0
    for url, status in links.items():
        try:
            x = parse_detail(client.get(url), url, source, status)
        except Missing:
            missing += 1
            continue
        except ValueError:
            broken += 1
            continue
        if x and keep(x) and not geo.outside_state(x.address):
            found.append(x)
    if broken + missing == len(links):
        raise RuntimeError(f"{source}: no lot page could be read. The site layout probably changed.")
    return found, len(links) - missing, f"{broken} lote(s) ilegíveis" if broken else ""


SOURCES = {name: (lambda client, name=name: scrape(client, name)) for name in SITES}
