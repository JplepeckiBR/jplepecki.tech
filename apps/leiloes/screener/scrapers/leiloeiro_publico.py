"""LeiloeiroPublico.com.br (Rodolfo Schöntag): the category page's own JSON lists every open property lot, each
description starting "CITY (UF):", so only Rio de Janeiro lot pages are opened.

Lot pages show a bid history and name court parties: only the fields below are read.
"""
import json
import re
from urllib.parse import quote, urljoin

from bs4 import BeautifulSoup

from .. import fields, geo, text
from ..http import Missing
from ..models import Listing
from .common import company, finish, illustrative, is_closed, keep, photos

NAME = "Leiloeiro Público"
SITE = "https://www.leiloeiropublico.com.br"
LIST = "https://api-lances.leiloeiropublico.com.br/sublotes/categoria/2"  # 2 = Imóveis
MAX_LOTS = 300
# Visit addresses may end in a building or development instead of the neighbourhood.
_NOT_BAIRRO = re.compile(r"(?i)^(ap|apto|apartamento|bl|bloco|sala|loja|casa|lote|quadra|ed|edif\w*|cond\w*|shopping|loteamento|gleba)\b")
_RJ = re.compile(r"^\s*([^():]+?)\s*\(RJ\)\s*:\s*(.*)$", re.S)


def rio_lots(data: str) -> tuple[int, list[dict]]:
    """(lots of every state, the ones in Rio de Janeiro)."""
    every = json.loads(data)
    return len(every), [lot for lot in every if _RJ.match(lot["Desc"])]


def lot_url(lot: dict) -> str:
    return f"{SITE}/DetalheLote.aspx?Leilao={lot['Leilao']}&Lote={lot['Lt']}&Sublote={lot['Slt']}"


def _case(digits: str) -> str:
    """"50626915820214025101" -> "5062691-58.2021.4.02.5101"."""
    return re.sub(r"^(\d{7})(\d\d)(\d{4})(\d)(\d\d)(\d{4})$", r"\1-\2.\3.\4.\5.\6", digits)


def parse_detail(html: str, lot: dict) -> Listing:
    soup = BeautifulSoup(html, "html.parser")
    for junk in soup(["script", "style", "option"]):
        junk.decompose()
    page = soup.get_text("\n", strip=True)
    cell = soup.select_one("#valor-lance-atual")
    if not cell or "Venda Pública:" not in page:
        raise ValueError(f"no lot table at {lot_url(lot)}")
    table = " ".join(cell.find_parent("table").get_text(" ", strip=True).split())

    city, what = _RJ.match(lot["Desc"]).groups()
    what = " ".join(what.split())
    x = Listing(source=NAME, url=lot_url(lot), title=f"{city} (RJ): {what}", auctioneer="Rodolfo da Rosa Schöntag")
    x.city = geo.canonical_city(city)

    head = " ".join(page[page.index("Venda Pública:"):].split())[:900].split(" Lote: ")[0]
    direct = "Venda Direta" in head or "V. Direta" in lot["St"]
    if m := re.search(r"\( ?(Judicial|Extrajudicial)\b", head):
        x.modality = m.group(1).lower()
    if m := re.search(r"Comitente: (.+?) (?:\(\d\d\.\d{3}\)|Local:|Data:)", head):
        name = re.sub(r" \((?:COMPREI|PGFN)\)", "", m.group(1).split(" | ")[0]).strip()
        x.seller = "PGFN" if name.startswith("PROCURADORIA-GERAL DA FAZENDA") else company(name)
    if direct:
        x.direct_sale, x.sale = 1, "venda_direta"
        x.date_1 = text.date_time(m.group(0)) if (m := re.search(r"Data: Até \d\d/\d\d/\d{4}", head)) else ""
    else:
        dates = [text.date_time(d) for d in re.findall(r"Data: (\d\d/\d\d/\d{4} \d\d:\d\d)", head)]
        x.date_1, x.date_2 = (dates + ["", ""])[:2]

    def value(label: str) -> float | None:
        m = re.search(rf"{label}: (R\$ ?[\d.,]+)", table)
        return text.money(m.group(1)) if m else None

    x.appraisal = value("Valor de Avaliação")
    x.price_1 = value("Oferta Mínima")  # the current minimum; a later round's is not published
    # Comprei's "Até <date>" is a rolling reference that stays a few days ahead, as the page itself warns: no deadline.
    if direct and re.search(r"(?i)\bcomprei\b|refer[êe]nciais", page):
        x.rolling, x.date_1, x.current_price = x.date_1[:10], "", True
    status = re.search(r"Status: (.+?) Visitas", table)
    x.closed = is_closed(status.group(1) if status else lot["St"])

    # "Descrição:" is the lot's own text; the sales terms follow.
    said = re.search(r"\nDescrição(?: do Bem)?:\s*(.*?)\n(?:Valor de Avaliação:|Lance Mínimo:|Considerações|Acesse o)", page, re.S)
    described = " ".join(said.group(1).split()) if said else ""
    registry = re.search(r"\nMatrícula\n([\d.]+(?:-?[A-Z]{1,3}\b)?)\s*\(Cnpj Do Cartório [\d./-]+\s+Nome Do Cartório ([^)]+)\)\s*:(.*?)"
                         r"\[\.\.\.\]", page, re.S)
    extract = ""
    if registry:
        x.matricula = registry.group(1).replace(".", "")
        x.cartorio = fields.tidy_cartorio(" ".join(registry.group(2).split()).title(), x.city)
        extract = " ".join(registry.group(3).replace('"', " ").split())
    visit = re.search(r"\nVisitação\n[^\n]*\(RJ\):\s*([^\n]+)", page)
    x.address = re.sub(r"\bED\.\s*", "EDIFÍCIO ", " ".join(visit.group(1).split())) if visit else described
    if visit:
        last = re.sub(r"[.\s]*CEP:?.*$", "", x.address).split(",")[-1].strip(" .")
        if x.address.count(",") >= 2 and re.fullmatch(r"[^\d]{3,40}", last) and not _NOT_BAIRRO.match(last):
            # The city of Rio has a closed list of neighbourhoods; elsewhere the page's word is taken.
            if x.city != geo.RIO or geo.locate(last) == (geo.RIO, geo.canonical_bairro(last.lower())):
                x.neighbourhood = geo.canonical_bairro(last.lower())
    else:
        x.neighbourhood = geo.district(x.city, described, described)
    if m := re.search(r"CEP:?\s*(\d{5})-?(\d{3})", x.address):
        x.cep = m.group(1) + m.group(2)

    bare = re.sub(r"[\d.,]+ (?:M²|HA|UN\.|VG\.)", " ", what, flags=re.I)
    x.kind = text.kind(bare, described)
    if x.kind == "outro" and re.match(r"(?i)lote\b|terrenos\b", bare):
        x.kind = "terreno"
    elif re.match(r"(?i)loja|imóvel industrial", bare):
        x.kind = "comercial"
    if m := re.search(r"([\d,]+) % FRAÇÃO", what):
        x.share = fields.number(m.group(1))
    # The figure in the heading is the lot's area; "1,00 UN." is a count.
    if m := re.search(r"([\d.]+,\d+) (M²|HA)\b", what, re.I):
        area = fields.number(m.group(1)) * (10_000 if m.group(2).upper() == "HA" else 1)
        setattr(x, "area_land" if x.kind in ("terreno", "rural") else "area_total", round(area, 2))
    # Some lots quote the registry instead of having a "Descrição:", and state the occupancy on its own line.
    if not x.matricula and (m := re.search(r"\nDescrição\n[^\n]*\nMatrícula ([\d.]+) \(", page)):
        x.matricula = m.group(1).replace(".", "")
    alone = re.search(r"\bImóvel (?:des)?ocupado\.", page)
    x.occupancy = text.occupancy(described, alone.group(0) if alone else "")
    if m := re.search(r"Autos:\s*(\d{20})", page):
        x.case_number = _case(m.group(1))
    if m := re.search(r"mais ([\d,]+)%[^.]{0,60}Taxa da Venda Pública|pagar ([\d,]+)% de comissão de leilão", page):
        x.commission = fields.number(m.group(1) or m.group(2))

    for a in soup.select('a[href*="arquivos."]'):
        label = text.norm(a.get_text(" ", strip=True))
        if "edital" in label:
            x.edital_url = x.edital_url or quote(a["href"], safe=":/?&=%")
        elif "matricula" in label:
            x.registry_url = x.registry_url or quote(a["href"], safe=":/?&=%")
    x.photos = photos(quote(urljoin(SITE, i.get("src") or i.get("data-src") or ""), safe=":/?&=%")
                      for i in soup.select('img[src*="/Foto/"], img[data-src*="/Foto/"]'))
    x.photos_illustrative = illustrative(page)
    x.description = described or extract
    return finish(x, x.title, described, extract)


def scrape(client) -> tuple[list[Listing], int, str]:
    total, lots = rio_lots(client.get(LIST))
    if not total:
        raise RuntimeError(f"{NAME}: zero lots found. The list probably changed.")
    found, read, broken = [], 0, 0
    for lot in lots[:MAX_LOTS]:
        try:
            x = parse_detail(client.get(lot_url(lot)), lot)
        except Missing:
            continue
        except ValueError:
            broken += 1
            continue
        read += 1
        if keep(x):
            found.append(x)
    if broken and not read:
        raise RuntimeError(f"{NAME}: no lot page could be read. The site layout probably changed.")
    over = max(0, len(lots) - MAX_LOTS)
    return found, read, ", ".join(filter(None, [f"{broken} lote(s) ilegíveis" if broken else "",
                                                f"{over} lote(s) além do limite" if over else ""]))


SOURCES = {NAME: scrape}
