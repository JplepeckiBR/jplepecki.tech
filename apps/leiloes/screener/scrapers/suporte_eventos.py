"""Suporte Leilões sites with the "/buscador" search and "/eventos/leilao/.../lote/..." pages.

Lot pages embed the record as `var lote = {...}`. That record also names the parties of a court case,
which are never read here.
"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import fields, geo, text
from ..http import Missing
from ..models import Listing
from .common import company, finish, illustrative, keep, photos, plain, street_address
from .suporte import _embedded, _number, next_page

# name: (home page, search filter)
SITES = {
    "Leilão Brasil": ("http://www.leilaobrasil.com.br", "uf=RJ&"),
    "Façanha Leilões": ("https://www.facanhaleiloes.com.br", ""),  # its state filter finds nothing
    "Alexandro Leiloeiro": ("https://www.alexandroleiloeiro.com.br", "uf=RJ&"),  # its search is empty: read from the home page
    "Ricart Leilões": ("https://www.ricartleiloes.com.br", ""),
}
MAX_PAGES = 40
_LOT = re.compile(r'href="((?:https?://[^"/]+)?/eventos/leilao/[^"]*?/lote/\d+/[^"#?]+)"')
_EVENT = re.compile(r'href="((?:https?://[^"/]+)?/eventos/leilao/\d+/[^"#?]+)"')
_LOT_PATH = re.compile(r"/eventos/leilao/[^\s\"'/?&]+/lote/\d+/[^\s\"'?&#<]+")
_NOT_PROPERTY = re.compile(r"\b(veiculo|placa|chassi|renavam|motocicleta|caminhao|sucata|bombas?|mobilia|itens|equipamentos?|maquinas?)\b")


def discover(client, base: str, query: str) -> list[str]:
    lots: dict[str, None] = {}
    for page in range(1, MAX_PAGES + 1):
        html = client.get(f"{base}/buscador?{query}page={page}")
        new = [u for u in (urljoin(base, h) for h in _LOT.findall(html)) if u not in lots]
        lots.update(dict.fromkeys(new))
        if not new or not next_page(html, page):
            break
    if not lots:  # the home page shows every auction, and an auction page names its lots
        events = dict.fromkeys(urljoin(base, h) for h in _EVENT.findall(client.get(f"{base}/")))
        for url in events:
            if not _NOT_PROPERTY.search(text.norm(url).replace("-", " ")):
                try:
                    lots.update(dict.fromkeys(urljoin(base, p.replace("%25", "%")) for p in _LOT_PATH.findall(client.get(url))))
                except Missing:
                    continue
    return list(lots)


def _date(v) -> str:
    return (v or {}).get("date", "")[:16] if isinstance(v, dict) else ""


def _section(body: str, start: str, stop: str) -> str:
    m = re.search(rf"\n(?:{start})\n(.*?)(?=\n(?:{stop})\n|\Z)", body, re.S)
    return " ".join(m.group(1).split()) if m else ""


def _month(name: str) -> int:
    names = "jan fev mar abr mai jun jul ago set out nov dez".split()
    start = text.norm(name)[:3]
    return names.index(start) + 1 if start in names else int(name) if name.isdigit() else 0


def parse_detail(html: str, url: str, source: str) -> Listing | None:
    """None when the lot is not a property."""
    lote = _embedded(html, "lote")
    if not lote:
        raise ValueError(f"no embedded lot record at {url}")
    bem = lote.get("bem") or {}
    leilao = lote.get("leilao") or {}
    soup = BeautifulSoup(html, "html.parser")
    links = [(plain(a), a["href"]) for a in soup.select("a[href]")]
    pictures = [i.get("src", "") for i in soup.select("img")]
    for junk in soup(["script", "style", "svg", "nav", "header", "footer"]):
        junk.decompose()
    body = soup.get_text("\n", strip=True)
    heading = soup.select_one("h1")
    title = (bem.get("siteTitulo") or plain(heading) or leilao.get("titulo") or "").strip()
    own = plain(lote.get("descricao") or "")
    if not bem.get("siteTitulo") and len(own) < 120 and (k := text.kind(own)) != text.kind(title) and k in text.norm(title):
        title = own  # an auction of several lots: the page's heading names them all
    description = plain(bem.get("siteDescricao") or "") or _section(body, "Descrição", "Observações|Formas de pagamento")
    notes = _section(body, "Observações", "Formas de pagamento|Histórico de Lances|Envie sua Proposta")
    flat = text.norm(f"{title} {description[:300]}")
    if _NOT_PROPERTY.search(text.norm(title)) or _NOT_PROPERTY.search(flat) and not bem.get("cidade") or (text.kind(title, description[:300]) == "outro"
                                      and not re.search(r"\b(imove(l|is)|predio|area)\b", flat)):
        return None

    if bem.get("uf") not in (None, "", "RJ"):
        return None
    x = Listing(source=source, url=url, title=title, description=description)
    street = ", ".join(p for p in (bem.get("endereco"), str(bem.get("numero") or "")) if p)
    x.address = street or plain(lote.get("descricao") or "") or (leilao.get("descricao") or "")[:200] or title
    x.appraisal = _number(lote.get("valorAvaliacao")) or _number(bem.get("valorAvaliacao"))
    x.price_1 = _number(lote.get("valorInicial"))
    x.date_1 = _date(leilao.get("data1")) or _date(leilao.get("dataProximoLeilao"))
    x.date_2 = _date(leilao.get("data2"))
    if x.date_2:
        x.price_2 = _number(lote.get("valorInicial2"))
    if leilao.get("vendaDireta") or bem.get("vendaDireta"):
        x.direct_sale, x.date_1, x.date_2 = 1, _date(leilao.get("dataLimitePropostas")) or x.date_1, ""
    if bem.get("uf") == "RJ" and bem.get("cidade"):
        x.city = geo.canonical_city(bem["cidade"])
        x.neighbourhood = geo.canonical_bairro(bem["bairro"]) if bem.get("bairro") else ""
    else:
        x.city, x.neighbourhood = geo.locate(x.address, title, description)
    cep = re.sub(r"\D", "", str(bem.get("cep") or ""))
    x.cep = cep if len(cep) == 8 else ""
    x.kind = text.kind(title, description)
    stated = re.search(r"Este im[óo]vel encontra-se (desocupado|ocupado)", body)
    x.occupancy = text.occupancy(f"imovel {stated.group(1)}" if stated else "", title, description, notes)
    kind_of_sale = re.search(r"\nTipo\n(Judicial|Extrajudicial)", body)
    x.modality = kind_of_sale.group(1).lower() if kind_of_sale else ""
    name = (leilao.get("leiloeiro") or {}).get("nome") or ""
    name = name or (m.group(1) if (m := re.search(r"\nLeiloeiro\n([^\n(]+)", body)) else "")
    x.auctioneer = name.strip().title()
    seller = re.search(r"\nComitente\n([^\n]+)", body)
    x.seller = company(seller.group(1)) if seller else ""
    for tax in lote.get("taxasCalculadas") or []:
        rule = tax.get("imposto") or {}
        if "comiss" in text.norm(rule.get("nome", "")) and rule.get("tipo") == 1:
            x.commission = _number(rule.get("valor"))
    case = re.search(r"\nN[úu]mero do Processo\n([\d.-]+)", body)
    x.case_number = case.group(1) if case else ""
    for label, href in links:
        if ".pdf" in href.lower() or "arquivo" in href.lower():
            name = text.norm(label)
            if name.startswith("edital") and not x.edital_url:
                x.edital_url = urljoin(url, href)
            elif re.search(r"\brgi\b|matricula|onus reais", name) and not x.registry_url:
                x.registry_url = urljoin(url, href)
    pictures = [u for u in pictures if re.search(r"suporteleiloes.*/(?:bens/\d+|lotes/imagens)/", u)]
    x.photos = photos(pictures)
    x.photos_illustrative = illustrative(body)
    # A later revaluation is written below the first one, each with its month.
    valuations = re.findall(r"Avalia[çc][ãa]o\s*:?\s*R\$\s*([\d.]+,\d{2})\s*\((\w+)/(\d{4})\)", f"{description} {notes} {body}")
    if valuations:
        latest = max(valuations, key=lambda v: (int(v[2]), _month(v[1])))
        x.appraisal = fields.number(latest[0])
    if x.appraisal and x.price_1 and abs(x.appraisal - 10 * x.price_1) < 0.01:
        x.appraisal = None  # exactly ten times the minimum: a zero too many, seen on Ricart
    finish(x, title, description, notes)
    if not x.address:  # the auction's heading or the first line of the text may hold it
        x.address = next((a for t in (leilao.get("titulo") or "", description[:200]) if (a := street_address(t))), "")
    return x


def scrape(client, source: str) -> tuple[list[Listing], int, str]:
    base, query = SITES[source]
    links = discover(client, base, query)
    if not links:
        raise RuntimeError(f"{source}: zero lots found. The site layout probably changed.")
    found, missing, broken = [], 0, 0
    for url in links:
        try:
            x = parse_detail(client.get(url), url, source)
        except Missing:
            missing += 1
            continue
        except ValueError:
            broken += 1
            continue
        if x and keep(x) and not geo.outside_state(x.address, x.title):
            found.append(x)
    if broken == len(links):
        raise RuntimeError(f"{source}: no lot page could be read. The site layout probably changed.")
    return found, len(links) - missing, f"{broken} lote(s) ilegíveis" if broken else ""


SOURCES = {name: (lambda client, name=name: scrape(client, name)) for name in SITES}
