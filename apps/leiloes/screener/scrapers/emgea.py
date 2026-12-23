"""Emgea, the federal asset-management company: its whole stock is on one server-rendered page.

The list stays up while sales are suspended and only the property pages say so, so one of them is read first.
"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import bank_fields, text
from ..http import Blocked, Client
from ..models import Listing

NAME = "Emgea"
BASE = "https://www.emgea.gov.br"


def _number(v: str) -> float | None:
    return bank_fields.area(v or "")  # "440000,00"; zero means not stated


def suspended(html: str) -> bool:
    return bool(re.search(r"ofertas publicas de imoveis[^.]{0,60}suspens", text.norm(html)))


def parse(html: str) -> tuple[list[Listing], int]:
    """(listings in RJ state, rows on the page)."""
    rows = BeautifulSoup(html, "html.parser").select("tr.imovel")
    listings = []
    for row in rows:
        place = row.get("data-localidade", "")
        link = row.select_one('a[href*="/imoveis/Detalhe/"]')
        if not place.startswith("RJ") or not link:
            continue
        x = Listing(source=NAME, url=urljoin(BASE, link["href"]), title=" ".join(link.get_text(" ").split()),
                    seller=NAME, sale="venda_direta", direct_sale=1, modality="extrajudicial")
        bank_fields.place(x, place[2:], row.get("data-bairro", ""))
        x.kind = bank_fields.kind(row.get("data-tipoimovel", ""))
        x.appraisal, x.price_1 = _number(row.get("data-precomercado")), _number(row.get("data-precovenda"))
        x.bedrooms = bank_fields.count(row.get("data-qtdquartos"))
        x.parking = bank_fields.count(row.get("data-garagem"))
        x.occupancy = {"ocupado": "ocupado", "desocupado": "livre"}.get(text.norm(row.get("data-ocupacao")),
                                                                        "desconhecido")
        lines = row.get_text("\n", strip=True)
        if m := re.search(r"Área Total:\s*([\d.,]+)", lines):
            x.area_total = bank_fields.area(m.group(1))
        if m := re.search(r"Área privativa:\s*([\d.,]+)", lines):
            x.area_private = bank_fields.area(m.group(1))
        if m := re.search(r"Endereço:\s*(.+)", lines):
            address = " ".join(m.group(1).split())
            x.cep = bank_fields.cep(address)
            address = re.split(r"\s+-\s+\d{5}-?\d{3}\b", address)[0]
            unit = re.search(r"\s+((?:Apto|Apartamento|Casa|Bloco|BL|Lote|LT|Sala|Loja)\b.*)$", address, re.I)
            x.address = (address[:unit.start()] if unit else address).strip(" ,")
            x.complement = unit.group(1) if unit else ""
        listings.append(x)
    return listings, len(rows)


def scrape(client: Client) -> tuple[list[Listing], int, str]:
    listings, total = parse(client.get(f"{BASE}/imoveis"))
    if not listings:
        raise RuntimeError(f"{NAME}: zero properties found in RJ. The page layout probably changed.")
    if suspended(client.get(listings[0].url)):
        raise Blocked(f"a Emgea suspendeu as ofertas; os {len(listings)} imóveis do RJ na página não estão à venda")
    return listings, total, ""


SOURCES = {NAME: scrape}
