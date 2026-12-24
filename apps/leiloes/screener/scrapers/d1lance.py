"""D1Lance: every property lot is on the map page; each lot page embeds the lot's data as JSON.

The JSON is the state of the page's own widgets (`wire:snapshot`). The list's links end in city and state,
so only RJ lot pages are opened.
"""
import json
import re
from urllib.parse import quote, urljoin

from bs4 import BeautifulSoup

from .. import fields, geo, text
from ..http import Missing
from ..models import Listing
from .common import company, finish, illustrative, is_closed, keep, photos, plain

NAME = "D1Lance"
BASE = "https://d1lance.com.br"
LIST = f"{BASE}/navegar-pelo-mapa?tipo_filtro=imoveis"
MEDIA = "https://midia.d1lance.com.br/public/"
_RJ_LOT = re.compile(r"/lote/[a-z0-9-]+rj/\d+$")


def lot_links(html: str) -> list[str]:
    links = (a["href"] for a in BeautifulSoup(html, "html.parser").select("a.link_para_detalhes_lote[href]"))
    return list(dict.fromkeys(urljoin(BASE, h) for h in links))


def _unwrap(value):
    """Livewire writes objects and lists as [value, {"s": type}]."""
    if isinstance(value, list):
        if len(value) == 2 and isinstance(value[1], dict) and "s" in value[1]:
            return _unwrap(value[0])
        return [_unwrap(v) for v in value]
    if isinstance(value, dict):
        return {k: _unwrap(v) for k, v in value.items()}
    return value


def _lot(soup: BeautifulSoup, url: str) -> dict:
    node = soup.find(attrs={"wire:key": "sidebar-" + url.rsplit("/", 1)[-1]})
    if not node:
        raise ValueError(f"no lot data at {url}")
    lot = _unwrap(json.loads(node["wire:snapshot"])["data"]["lote"])
    return lot[0] if isinstance(lot, list) else lot


def _when(value: str | None) -> str:
    return (value or "")[:16]


def _amount(value) -> float | None:
    return float(value) if value and float(value) else None


def parse_detail(html: str, url: str) -> Listing:
    soup = BeautifulSoup(html, "html.parser")
    lot = _lot(soup, url)
    auction = lot.get("leilao") or {}
    goods = [b for b in lot.get("bens_do_lote") or [] if b.get("imovel")]
    good = goods[0] if goods else {}
    estate = good.get("imovel") or {}
    place = good.get("endereco") or {}
    for junk in soup(["script", "style", "svg"]):
        junk.decompose()
    body = plain(soup)

    name = lot.get("titulo_lote", "").strip(" -")
    x = Listing(source=NAME, url=url, title=f"{name} - {lot.get('titulo_do_lote', '')}".strip(" -"), auctioneer=NAME)
    x.kind = text.kind((good.get("categoria") or {}).get("nome", ""), name)
    if x.kind == "outro":
        x.kind = text.kind((good.get("tipo_bem") or {}).get("nome", ""))
    description = " ".join(plain(t) for t in (lot.get("descricao_lote"), good.get("descricao_do_bem"),
                                              good.get("informacoes_complementares")) if t)
    x.description = description

    city = (place.get("cidade") or {}).get("nome", "")
    x.city = geo.canonical_city(city)
    if place.get("bairro"):
        x.neighbourhood = geo.canonical_bairro(place["bairro"])
    x.address = ", ".join(p.strip() for p in (place.get("rua"), place.get("numero")) if p and p.strip())
    extra = place.get("complemento") or ""
    x.complement = fields.complement(extra)
    if m := re.search(r"(?i)\b(?:condom[íi]nio|edif[íi]cio)\s+([^,;/()-]{3,50})", extra):
        x.condo = m.group(1).strip()
    cep = re.sub(r"\D", "", place.get("cep") or "")
    x.cep = cep if len(cep) == 8 and cep[0] == "2" else ""  # RJ's start with 2; others are typing errors

    mode = text.norm((lot.get("modalidade") or auction.get("modalidade") or {}).get("nome", ""))
    mode = mode or text.norm((lot.get("leilao_detalhes") or {}).get("modalidade", ""))
    direct = lot.get("venda_direta") or {}
    if "venda direta" in mode:
        x.sale, x.direct_sale = "venda_direta", 1
        # The suggested value is not the floor where the site says it takes proposals from a share of it. The seller
        # is not bound to accept any.
        suggested = _amount(direct.get("valor_sugerido") or lot.get("valor_primeira_praca"))
        lowest = _amount(direct.get("minimo"))
        x.price_1 = min((v for v in (lowest, suggested) if v), default=None)
        if suggested and x.price_1 < suggested:
            x.price_suggested = suggested
        if re.search(r"vendedor nao e obrigado a aceitar|aprovacao do vendedor|eventual aprovacao", text.norm(body)):
            x.flags.append("sujeito_aprovacao")
        x.date_1 = _when(lot.get("data_hora_final_primeira_praca") or direct.get("ate"))
    else:
        if "judicial" in mode:
            x.modality = "extrajudicial" if "extra" in mode else "judicial"
        x.price_1, x.date_1 = _amount(lot.get("valor_primeira_praca")), _when(lot.get("data_hora_final_primeira_praca"))
        x.price_2, x.date_2 = _amount(lot.get("valor_segunda_praca")), _when(lot.get("data_hora_final_segunda_praca"))
    x.commission = _amount(direct.get("comissao") if x.direct_sale else auction.get("comissao_leilao"))
    # The appraisal only when the page shows it: a direct sale's data repeats the asking price there.
    if m := re.search(r"Avaliação:\s*(R\$\s*[\d.,]+)", body):
        x.appraisal = text.money(m.group(1))
    x.occupancy = text.occupancy(f"imovel {estate.get('ocupacao') or ''}")
    # Some lots say "desocupado" in one place and "Imóvel ocupado" in the description: then neither counts.
    said = re.search(r"Ocupação:\s*Imóvel (ocupado|desocupado)", description)
    if said and x.occupancy != "desconhecido" and (said.group(1) == "ocupado") != (x.occupancy == "ocupado"):
        x.occupancy = "desconhecido"
    x.closed = is_closed(lot.get("status", ""))
    if str(lot.get("aceita_financiamento")) == "1":
        x.financing = True
    x.bedrooms = int(estate["quartos"]) if estate.get("quartos") else None
    x.parking = int(estate["vagas_garagem"]) if estate.get("vagas_garagem") else None
    registry = estate.get("matricula") or ""
    x.matricula = fields.matricula(f"matrícula {registry}")
    x.cartorio = fields.cartorio(registry)
    seller = (auction.get("comitente") or {}).get("pessoa") or {}
    if seller.get("tipo_pessoa") == "PESSOA_JURIDICA":
        x.seller = company(seller.get("nome", ""))
    if text.norm(good.get("direito_ou_propriedade", "")).startswith("direito"):
        x.flags.append("direitos")

    if node := soup.select_one("[data-edital-url]"):
        x.edital_url = urljoin(BASE, node["data-edital-url"])
    # The registry PDF, when the page's own button opens it without a login.
    open_docs = {a.get("data-id") for a in soup.select("a.download_documento_lote")
                 if a.get("data-restrito") != "1" and text.norm(a.get("data-arquivo", "")).startswith("matricula")}
    medias = lot.get("midias_do_lote") or []
    for media in json.loads(medias) if isinstance(medias, str) else medias:
        if str(media.get("midia_id")) in open_docs:
            x.registry_url = MEDIA + quote((media.get("midias") or {}).get("url", ""))
            break
    x.photos = photos(a["href"] for a in soup.select("#lightgallery a[href]"))
    x.photos_illustrative = illustrative(html)  # said in the sale terms, inside the page data

    # "com + de 4.000 m²" is not the area, and a matrícula's "no seu todo" figures are the whole plot's.
    measured = re.sub(r"(?i)\bno seu todo\b.{0,400}?[\d.]+(?:,\d+)?\s*m²", "", description)
    finish(x, measured, re.sub(r"\+ de [\d.]+\s*m²", "", x.title))
    # Only the lot's own case: a description also cites the cases behind liens on the property.
    number = re.search(r"Número do Processo:\s*(\d[\d.\-]{9,})", body)
    x.case_number = number.group(1).rstrip(".-") if number else ""
    # "Área construída" of the page, when the description did not say which area it is.
    built, land = estate.get("area_construida"), estate.get("area_terreno")
    if built and x.area_private is None and x.area_total is None:
        x.area_total = fields.number(str(built)) or None
    if land and x.area_land is None and x.kind != "apartamento":
        x.area_land = fields.number(str(land)) or None
    # The page sums up the sale's debts in one of two set phrases.
    if m := re.search(r"Dívidas: (?:os débitos do imóvel são do (comprador)|o imóvel é vendido (livre) de débitos)", body):
        who = "comprador" if m[1] else "vendedor"
        x.debt_iptu, x.debt_condo = x.debt_iptu or who, x.debt_condo or who
    # Arrears and who pays them are stated outside the description, in the page's own summary.
    if m := re.search(r"Débitos informados(.*?)(?:Custos mensais|Descrição da matrícula|Comissão do leiloeiro|$)", body):
        if iptu := re.search(r"IPTU:\s*(R\$\s*[\d.,]+)", m.group(1)):
            x.debt_iptu_amount = text.money(iptu.group(1))
        if condo := re.search(r"Condomínio:\s*(R\$\s*[\d.,]+)", m.group(1)):
            x.debt_condo_amount = text.money(condo.group(1))
        for key, value in fields.debts(m.group(1)).items():
            if getattr(x, key) in (None, ""):
                setattr(x, key, value)
    return x


def scrape(client) -> tuple[list[Listing], int, str]:
    links = lot_links(client.get(LIST))
    if not links:
        raise RuntimeError(f"{NAME}: zero lots found. The site layout probably changed.")
    wanted = [u for u in links if _RJ_LOT.search(u)]
    listings, missing, broken = [], 0, 0
    for url in wanted:
        try:
            x = parse_detail(client.get(url), url)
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
