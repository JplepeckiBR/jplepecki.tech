"""Caixa's official list of properties for sale in Rio de Janeiro state.

Caixa usually answers automated downloads with a CAPTCHA. Each run asks for the official CSV once with the
normal client; if that is refused, the committed copy (downloaded in a browser) is used. Never work around it.
"""
import csv
import re
from pathlib import Path

import httpx

from .. import bank_fields, geo, sfi, text
from ..http import Blocked, Missing
from ..models import Listing

NAME = "Caixa"
FILE = Path("data/caixa/Lista_imoveis_RJ.csv")
URL = "https://venda-imoveis.caixa.gov.br/listaweb/Lista_imoveis_RJ.csv"
PHOTO = "https://venda-imoveis.caixa.gov.br/fotos/F{}21.jpg"  # named after the property number; linked, not fetched
# Caixa's own copy of the matrícula. The CSV does not give it; auctioneers' links to it all have this shape (118 of 118).
REGISTRY = "https://venda-imoveis.caixa.gov.br/editais/matricula/RJ/{}.pdf"
_SALES = {"licitacao aberta": "licitacao_aberta", "venda online": "venda_online",
          "venda direta online": "venda_direta", "venda direta": "venda_direta"}


def _sale(mode: str) -> str:
    m = text.norm(mode)
    return "leilao" if m.startswith("leilao") else _SALES.get(m, "")


def _describe(x: Listing) -> None:
    """Read the fixed phrases of the CSV's description column."""
    d = text.norm(x.description)
    for attr, label in (("area_total", "area total"), ("area_private", "area privativa"),
                        ("area_land", "area do terreno")):
        if m := re.search(rf"([\d.,]+) de {label}", d):
            size = bank_fields.area(m.group(1))
            setattr(x, attr, size if size and size >= 8 else None)  # 0.01 is Caixa's "not stated"
    for attr, pattern in (("bedrooms", r"(\d+) qto\(s\)"), ("suites", r"(\d+) suite"),
                          ("parking", r"(\d+) vaga\(s\)")):
        if m := re.search(pattern, d):
            setattr(x, attr, bank_fields.count(m.group(1)))


def _split_address(value: str) -> tuple[str, str]:
    """("street, N. 10", "Apto 101, BL 2")."""
    value = re.sub(r"\s+", " ", value).strip()
    m = re.match(r"(.*?, N\. [^,]*)(?:,\s*(.*))?$", value)
    if not m:
        return value, ""
    return m.group(1), re.sub(r"\b(Apto|BL|LT|QD|CS) \.(?=,|$)", "", m.group(2) or "").strip(" ,")


def _money(v: str) -> float | None:
    try:
        return float(v.strip().replace(".", "").replace(",", ".")) or None
    except ValueError:
        return None


def parse(data: str) -> list[Listing]:
    rows = list(csv.reader(data.splitlines(), delimiter=";"))
    head = next((i for i, r in enumerate(rows) if len(r) > 5 and r[1].strip() == "UF"), None)
    if head is None:
        raise RuntimeError(f"{NAME}: the CSV header changed")
    names = [text.norm(c) for c in rows[head]]
    listings = []
    for row in rows[head + 1:]:
        if len(row) < len(names):
            continue
        r = dict(zip(names, (c.strip() for c in row)))
        description, mode = r["descricao"], r["modalidade de venda"]
        address, complement = _split_address(r["endereco"])
        x = Listing(source=NAME, url=r["link de acesso"], title=description.split(",")[0],
                    address=address, complement=complement, description=description,
                    bank_ref=sfi.ref(r["link de acesso"].partition("hdnimovel=")[2]))
        if x.bank_ref:
            x.photos = [PHOTO.format(x.bank_ref.zfill(13))]
            x.registry_url = REGISTRY.format(x.bank_ref.zfill(13))
        x.city = geo.canonical_city(r["cidade"])
        x.neighbourhood = geo.canonical_bairro(r["bairro"])
        x.kind = bank_fields.kind(x.title)
        x.sale, x.seller = _sale(mode), NAME
        x.financing = {"sim": True, "nao": False}.get(text.norm(r.get("financiamento", "")))
        _describe(x)
        x.price_1, x.appraisal = _money(r["preco"]), _money(r["valor de avaliacao"])
        x.direct_sale = int("venda" in text.norm(mode))
        x.modality = "extrajudicial"
        listings.append(x)
    return listings


def scrape(client=None, path: Path | None = None) -> tuple[list[Listing], int, str]:
    refused = ""
    if client is not None and path is None:
        try:
            data = client.get(URL, encoding="latin-1")
            return _result(data, "")
        except (Blocked, Missing, httpx.HTTPError) as e:
            refused = f"; o site não entregou a lista agora ({type(e).__name__})"
        except RuntimeError:  # answered with something that is not the list
            refused = "; o site não entregou a lista agora (resposta não é o CSV)"
    path = path or FILE
    if not path.exists():
        raise Blocked(f"sem o arquivo {path}; baixe a lista do RJ no site da Caixa")
    return _result(path.read_text(encoding="latin-1"), refused)


def _result(data: str, refused: str) -> tuple[list[Listing], int, str]:
    listings = parse(data)
    if not listings:
        raise RuntimeError(f"{NAME}: zero properties found. The file layout probably changed.")
    made = re.search(r"\d{2}/\d{2}/\d{4}", data[:300])
    note = f"arquivo da Caixa de {made.group(0)}" if made else "data do arquivo desconhecida"
    return listings, len(listings), note + refused


SOURCES = {NAME: scrape}
