"""Sold (Superbid group): the site is a JavaScript shell, so this reads the offer search its own pages request,
without login or key, asking only for open real-estate offers in Rio de Janeiro state.

Replies carry the seller's phone numbers and the edital's free text: only the fields below are read.
"""
import json
import re
from urllib.parse import quote

from .. import fields, geo, text
from ..models import Listing
from .common import company, finish, keep, photos, plain

NAME = "Sold"
SITE = "https://www.sold.com.br"
SEARCH = ("https://offer-query.superbid.net/offers/?portalId=[2,15]&locale=pt_BR&timeZoneId=America/Sao_Paulo"
          "&searchType=opened&filter=product.productType.description:imoveis;product.location.state:"
          + quote("Rio de Janeiro"))
PAGE_SIZE, MAX_PAGES = 100, 5
KINDS = {"apartamentos": "apartamento", "casas": "casa", "salas": "comercial", "galpoes": "comercial",
         "predios": "comercial", "negocios": "comercial", "terrenos urbanos": "terreno"}
# "1ª Praça: Fechamento: 06/jan/2027, a partir das 10h40 com Valor Mínimo de Venda de R$ 319.876,72 2ª Praça: ..."
_PRACA = re.compile(r"([12])[ªa] Pra[çc]a:.{0,90}?Fechamento:\s*(\d\d)/([a-z]{3})/(\d{4}),? a partir das (\d{1,2})h(\d\d) "
                    r"com Valor M[íi]nimo de Venda de (R\$\s*[\d.]+,\d\d)", re.I)
_MONTHS = "jan fev mar abr mai jun jul ago set out nov dez".split()
_LEGAL = re.compile(r"\b(associacao|companhia|fundo|seguros|cooperativa)\b")


def _area(value) -> float | None:
    """The template's figures: "8618.76", "28,97" or "" when the seller left it out."""
    s = str(value or "").strip()
    return (fields.number(s) or None) if re.fullmatch(r"\d[\d.,]*", s) else None


def parse(offer: dict) -> Listing:
    product, auction = offer["product"], offer["auction"]
    sheet = {q["id"]: str(q.get("value") or "").strip()
             for g in (product.get("template") or {}).get("groups") or [] for q in g["properties"]}
    title = " ".join(product["shortDesc"].split())
    body = plain(product.get("detailedDescription") or "")
    slug = re.sub(r"[^a-z0-9]+", "-", text.norm(title)).strip("-")
    x = Listing(source=NAME, url=f"{SITE}/oferta/{slug}-{offer['id']}", title=title, description=body)

    address = sheet.get("endereco", "").replace("¿", "-")
    if not address and (m := re.search(r"Endere[çc]o(?: Completo)?\s*[-:]?\s*(.{10,160}?CEP:?\s*\d{5}-?\d{3})", body)):
        address = m.group(1)
    x.address = address
    # The city written in the address wins: the seller sometimes picks the wrong one in the location fields.
    named = re.findall(r"([^\W\d_][^,/\-\d]*?)\s*(?:/|,)\s*RJ\b", address)
    x.city = ((geo.canonical_city(named[-1].strip()) if named else "")
              or geo.canonical_city((product.get("location") or {}).get("city", "").rsplit(" - ", 1)[0]))
    bare = re.sub(r"\s*\([^)]*\)", "", address)
    x.neighbourhood = geo.district(x.city, bare, bare) if x.city else ""
    if not x.neighbourhood and x.city == geo.RIO:
        city, hood = geo.locate(address, title)
        x.neighbourhood = hood if city == geo.RIO else ""
    if m := re.search(r"(?<!\d)(\d{5})-?(\d{3})(?!\d)", address):
        x.cep = m.group(1) + m.group(2)
    x.kind = KINDS.get(text.norm((product.get("subCategory") or {}).get("description", ""))) or text.kind(title)

    x.area_private = _area(sheet.get("areaprivativa"))
    x.area_total = _area(sheet.get("areatotal")) or _area(sheet.get("areaconstruida"))
    x.area_land = _area(sheet.get("areadoterreno"))
    matricula = sheet.get("matricula", "").replace(".", "")
    x.matricula = matricula if re.fullmatch(r"\d{2,7}", matricula) else ""
    x.occupancy = text.occupancy(f"imovel {sheet.get('situacao', '')}", title.replace("|", ". "), body)

    x.price_1 = offer.get("price") or None
    x.date_1 = (offer.get("endDate") or "")[:16]
    if text.norm(auction.get("modalityDesc") or "") != "leilao":  # "Tomada de preço": proposals until the date
        x.direct_sale, x.sale = 1, "venda_direta"
    praças = {m[1]: (f"{m[4]}-{_MONTHS.index(m[3].lower()) + 1:02d}-{m[2]} {int(m[5]):02d}:{m[6]}", text.money(m[7]))
              for m in _PRACA.finditer(body) if m[3].lower() in _MONTHS}
    # Only when both are stated and the offer's own price is one of them, so the text is about this lot.
    if set(praças) == {"1", "2"} and x.price_1 in (praças["1"][1], praças["2"][1]):
        (x.date_1, x.price_1), (x.date_2, x.price_2) = praças["1"], praças["2"]
    # In a "tomada de preço" the offer's price buys at once: proposals are taken from the minimum the site states,
    # for the seller to accept or refuse. A minimum of a cent states none.
    lowest = (offer.get("offerDetail") or {}).get("currentMinBid") or 0
    if x.direct_sale and x.price_1 and 1 < lowest < x.price_1:
        x.price_1, x.price_suggested = float(lowest), x.price_1
    if re.search(r"(?:venda|lances) condiciona(?:l|is)\b|(?:sob|sujeit[oa]s? a) aprovacao d[oa] (?:vendedor|comitente)", text.norm(body)):
        x.flags.append("sujeito_aprovacao")
    if m := re.search(r"Valor Avaliado\s*:\s*(R\$\s*[\d.,]+)", body):
        x.appraisal = text.money(m.group(1))
    if (product.get("judicial") or {}).get("processNumber"):
        x.modality = "judicial"
    elif re.search(r"fiduciari|9\.?514|leilaoalienacao", text.norm(f"{sheet.get('tipodevenda', '')} {body}")):
        x.modality = "extrajudicial"

    seller = " ".join(((offer.get("seller") or {}).get("name") or "").split())
    x.seller = company(seller) or (seller if _LEGAL.search(text.norm(seller)) else "")
    if text.norm((offer.get("store") or {}).get("name", "")) == "sold":
        x.auctioneer = "Sold Leilões"
    x.commission = (offer.get("groupOffer") or {}).get("commissionPercent") or None
    for a in product.get("attachments") or []:
        name = text.norm(a.get("originalFileName", ""))
        if "edital" in name:
            x.edital_url = x.edital_url or a["link"]
        elif re.search(r"matr|certidao.*onu", name):
            x.registry_url = x.registry_url or a["link"]
    x.photos = photos(p.get("link") for p in product.get("galleryJson") or [] if p.get("type") == "photo")
    status = offer.get("offerStatus") or {}
    x.closed = any(status.get(k) for k in ("closed", "sold", "removed"))
    # IPTU falling due after the sale is the buyer's anyway: only the arrears say something.
    finish(x, title, re.sub(r"D[ée]bitos de IPTU ap[óo]s o encerramento[^.]*\.", "", body))
    # A process quoted in the text is some lawsuit about the property, not the sale's own case.
    x.case_number = (product.get("judicial") or {}).get("processNumber") or ""
    if re.search(r"(?i)condom[íi]nio, anteriores e posteriores[^.]*por conta do comprador", body):
        x.debt_condo = x.debt_condo or "comprador"
    who = sheet.get("responsabilidadedopagamentodosdebitos", "")
    if who in ("vendedor", "comprador"):
        x.debt_iptu, x.debt_condo = x.debt_iptu or who, x.debt_condo or who
    return x


def scrape(client) -> tuple[list[Listing], int, str]:
    offers: dict[int, dict] = {}
    total = 0
    for page in range(1, MAX_PAGES + 1):
        reply = json.loads(client.get(f"{SEARCH}&pageNumber={page}&pageSize={PAGE_SIZE}"))
        total = reply["total"]
        new = {o["id"]: o for o in reply["offers"] if o["id"] not in offers}
        offers.update(new)
        if not new or len(offers) >= total:
            break
    if not offers:
        raise RuntimeError(f"{NAME}: zero lots found. The search probably changed.")
    found = [x for x in (parse(o) for o in offers.values()) if keep(x)]
    return found, len(offers), "" if len(offers) >= total else f"{total - len(offers)} lote(s) além do limite"


SOURCES = {NAME: scrape}
