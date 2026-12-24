"""Sites on the "Leilões Judiciais" platform: the public list is JSON from a form post to /core/api/get-lotes.

One record holds everything the lot page shows, so lot pages are not fetched.
"""
import json
import re

from bs4 import BeautifulSoup

from .. import fields, geo, text
from ..http import Client
from ..models import Listing
from .auctioneer import complete, kind, post
from .common import company, is_closed, photos, plain

SITES = {"Rio Leilões": "https://www.rioleiloes.com.br", "HD Leilões": "https://www.hdleiloes.com.br",
         "Fábio Leilões": "https://www.fabioleiloes.com.br", "Gilson Leilões": "https://www.gilsonleiloes.com.br",
         "Carlo Ferrari Leilões": "https://www.carloferrarileiloes.com.br", "Deonízia Leilões": "https://www.deonizialeiloes.com.br",
         "Giordano Leilões": "https://www.giordanoleiloes.com.br", "Rigolon Leilões": "https://www.rigolonleiloes.com.br"}
MAX_PAGES = 20


def _money(v) -> float | None:
    try:
        return float(v) or None
    except (TypeError, ValueError):
        return None


def parse_item(item: dict, source: str, base: str) -> Listing | None:
    title = " ".join(str(item.get("nm_titulo_lote") or "").split())
    notice = plain(BeautifulSoup(item.get("nm_descricao") or "", "html.parser"))
    description = notice[:2000]
    x = Listing(source=source, url=f"{base}/leilao/index/leilao_id/{item['leilao_id']}/lote/{item['lote_id']}",
                title=title, address=title, auctioneer=str(item.get("nm_leiloeiro") or ""))
    street = re.search(r"\b(?:Rua|Avenida|Av\.|Estrada|Travessa|Praça|Alameda|Rodovia)\s(?:[^.;]|\.(?=\d)){5,140}", notice)
    x.address = " ".join(street.group(0).split()) if street and not fields.names_people(street.group(0)) else title
    x.city = geo.canonical_city(item["nm_cidade"]) if item.get("nm_cidade") else ""
    if x.city == geo.RIO:
        x.neighbourhood = geo.locate(x.address, title, description)[1]
    x.price_1 = _money(item.get("vl_lanceinicial"))
    x.price_2 = _money(item.get("vl_lanceinicialsegundoleilao"))
    if x.price_2 == x.price_1:  # the field repeats the first round when no lower minimum was entered
        x.price_2 = None
    # Only the running round has a date.
    x.date_1 = str(item.get("dt_fechamento") or "")[:16]
    heading = f"{item.get('nm_titulo_leilao') or ''}"
    if re.search(r"venda direta", text.norm(f"{heading} {title}")):
        x.direct_sale, x.sale, x.price_2 = 1, "venda_direta", None
    if re.search(r"justica|\bvara\b|comarca|\bcaex\b|\btrt\b|tribunal", text.norm(heading)):
        x.modality = "judicial"
    x.seller = company(heading.split(" - ")[0]) if "judicial" != x.modality else ""
    x.closed = is_closed(str(item.get("nm_statuslote") or ""))
    x.photos = photos([f.get("nm_path_completo", "") for f in item.get("fotos") or []])
    for doc in item.get("anexos") or []:
        name, url = text.norm(doc.get("nm") or ""), doc.get("nm_path_completo") or ""
        if "edital" in name and not x.edital_url:
            x.edital_url = url
        elif re.search(r"matricula|\brgi\b|onus", name) and not x.registry_url:
            x.registry_url = url
    x.kind = kind(title, str(item.get("nm_subcategoria") or ""), description[:200])
    x.occupancy = text.occupancy(title, description)
    return complete(x, description, notice)


def _page(client: Client, base: str, page: int, state: str) -> dict:
    form = {"pg": page, "tipo": "imoveis", "categoria": "", "estado": state, "cidade": "",
            "valor_min": 0, "valor_max": 0, "palavra_chave": ""}
    return json.loads(post(client, f"{base}/core/api/get-lotes", form))


def scrape(client: Client, source: str) -> tuple[list[Listing], int, str]:
    base = SITES[source]
    items: dict[int, dict] = {}
    for page in range(1, MAX_PAGES + 1):
        data = _page(client, base, page, "RJ")
        items.update((i["lote_id"], i) for i in data["items"])
        if page >= int(data.get("totalPages") or 0):
            break
    if not items and _page(client, base, 1, "")["items"]:
        return [], 0, "nenhum lote no RJ hoje"
    if not items:
        raise RuntimeError(f"{source}: zero lots found. The site probably changed.")
    # The "tipo" filter is not applied by the server, so vehicles come along.
    lots = [i for i in items.values() if text.norm(i.get("nm_categoria") or "") == "imoveis" and i.get("nm_estado") == "RJ"]
    if not any("nm_categoria" in i for i in items.values()):
        raise RuntimeError(f"{source}: lots without a category. The site probably changed.")
    if not lots:
        return [], 0, "nenhum imóvel no RJ hoje"
    return [x for i in lots if (x := parse_item(i, source, base))], len(lots), ""


SOURCES = {name: (lambda client, name=name: scrape(client, name)) for name in SITES}
