"""Caixa's official list of properties for sale in Rio de Janeiro state.

Caixa answers automated downloads with a CAPTCHA, so this module never contacts the site. Download the CSV
in a browser and save it as data/caixa/Lista_imoveis_RJ.csv.
"""
import csv
import re
from pathlib import Path

from .. import geo, text
from ..http import Blocked
from ..models import Listing

NAME = "Caixa"
FILE = Path("data/caixa/Lista_imoveis_RJ.csv")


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
        x = Listing(source=NAME, url=r["link de acesso"], title=description.split(",")[0],
                    address=re.sub(r"\s+", " ", r["endereco"]), description=description)
        x.city = geo.canonical_city(r["cidade"])
        x.neighbourhood = geo.canonical_bairro(r["bairro"])
        x.kind = text.kind(description)
        x.price_1, x.appraisal = _money(r["preco"]), _money(r["valor de avaliacao"])
        x.direct_sale = int("venda" in text.norm(mode))
        x.modality = "extrajudicial"
        listings.append(x)
    return listings


def scrape(client=None, path: Path | None = None) -> tuple[list[Listing], int, str]:
    path = path or FILE
    if not path.exists():
        raise Blocked(f"sem o arquivo {path}; baixe a lista do RJ no site da Caixa")
    data = path.read_text(encoding="latin-1")
    listings = parse(data)
    if not listings:
        raise RuntimeError(f"{NAME}: zero properties found. The file layout probably changed.")
    made = re.search(r"\d{2}/\d{2}/\d{4}", data[:300])
    note = f"arquivo da Caixa de {made.group(0)}" if made else "data do arquivo desconhecida"
    return listings, len(listings), note
