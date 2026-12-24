"""Banco do Brasil's own portal, Seu Imóvel BB. Sales are run by a partner; the portal lists them all."""
import json
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import fields, bank_fields, geo, text
from ..http import Client, Missing
from ..models import Listing

NAME = "Seu Imóvel BB"
BASE = "https://seuimovelbb.com.br"
SELLER = "Banco do Brasil"
MAX_PAGES = 20
_ADDRESS = re.compile(r"\b((?:Rua|Avenida|Av\.|Estrada|Praça|Praia|Travessa|Alameda|Rodovia)\s[^,;()]{1,80}?)"
                      r"(?:,\s*|\s+(?=n[º°]))(?:n[º°.]+\s*|número\s*)?(\d+(?:-[A-Z]\b)?)", re.I)


def _visible(card, selector: str) -> str:
    """Text of the first matching element that is not hidden with Bootstrap's d-none."""
    for el in card.select(selector):
        if not any("d-none" in (e.get("class") or []) for e in [el, *el.parents]):
            return " ".join(el.get_text(" ").split())
    return ""


def parse_cards(html: str) -> list[Listing]:
    listings = []
    for card in BeautifulSoup(html, "html.parser").select("div.card.carta"):
        link = card.select_one('a[href*="/imovel/id/"]')
        place = _visible(card, ".localidade")
        if not link or not place.endswith("- RJ"):
            continue
        label = _visible(card, ".tipo")
        x = Listing(source=NAME, url=urljoin(BASE, link["href"]), title=f"{label} - {place}" if label else place, seller=SELLER,
                    modality="extrajudicial")
        x.city = geo.canonical_city(place.rsplit("-", 1)[0].strip())
        x.kind = bank_fields.kind(label)
        x.price_1 = text.money(_visible(card, ".valor"))
        x.appraisal = text.money(_visible(card, ".avaliacao"))
        rows = [t for el in card.select(".leilao") if "d-none" not in el["class"] and (t := el.get_text(" ", strip=True))]
        if any(text.norm(t).startswith("leilao") for t in rows):
            x.sale = "leilao"
            x.date_1 = next((d for t in rows if (d := text.date_time(t))), "")
        elif rows:
            x.sale, x.direct_sale = "venda_direta", 1
        x.auctioneer = _visible(card, ".parceiro").removeprefix("Parceiro:").strip()
        listings.append(x)
    return listings


def parse_detail(html: str, x: Listing) -> Listing:
    soup = BeautifulSoup(html, "html.parser")
    heading = next((h for h in soup.select(".box-description h4") if "Descri" in h.get_text()), None)
    body = heading.find_next_sibling("div") if heading else None
    if body is None:
        raise ValueError(f"no description at {x.url}")
    x.description = " ".join(body.get_text(" ").split())
    if m := _ADDRESS.search(x.description):
        x.address = f"{m.group(1).strip()}, {m.group(2)}"
        rest = x.description[m.end():m.end() + 120]
        if b := re.match(r"(?:,\s*(?:casa|apto|apartamento|bloco|loja|sala)\b[^,]*)*,\s*(?:no |na )?(?:bairro )?([^,.;]{3,40}?)\s*,\s*(?:no )?(?:Município|Cidade|Nesta|"
                         + re.escape(x.city) + ")", rest, re.I):
            if not re.match(r"(vaga|loja|lote|quadra|casa|apto|bloco|sala)\b", text.norm(b.group(1))):
                x.neighbourhood = geo.canonical_bairro(b.group(1))
    if not x.neighbourhood:
        if b := re.search(r"\bbairro(?: de| do| da)?\s*:?\s+([^,.;()/–-]{3,40})", x.description, re.I):
            x.neighbourhood = geo.canonical_bairro(b.group(1).strip())
        elif x.city == geo.RIO:
            x.neighbourhood = geo.locate(x.address, description=x.description)[1]
    bank_fields.from_description(x)
    x.matricula = x.matricula.replace(".", "")
    if m := re.search(r"matr[íi]cula\s*(?:de\s*)?(?:n[º°.]*\s*)?[\d.]+\s+d[oa]\s+([^.;]*?(?:Of[íi]cio|Circunscri|CRI|RGI|"
                      r"Registro)[^.;]*)", x.description, re.I):
        x.cartorio = re.split(r"\s+[a-z]\)", m.group(1))[0].strip()
    x.cartorio = x.cartorio or fields.cartorio(x.description)
    if not x.kind or x.kind == "outro":  # some cards carry no type label
        first = re.search(r"Imóvel\s+[^:]{0,40}:\s*([^,]{3,60})", x.description)
        x.kind = bank_fields.kind(first.group(1)) if first else x.kind
    # "Imóvel Urbano Residencial, Prédio nº 582 - casa IV": the bank's card calls any building a "Prédio".
    if x.kind == "comercial" and re.search(r"residencial\W+predio\b.{0,60}\bcasa\b", text.norm(x.description)):
        x.kind = "casa"
    if re.search(r"usucapiao", text.norm(x.description)):
        x.flags = ["posse_disputada"]  # that suit is the claim to the property: one warning, not two
    elif re.search(r"acao judicial", text.norm(x.description)):
        x.flags = ["acao_judicial"]
    number = x.url.rsplit("/", 1)[-1]
    x.photos_illustrative = True  # "As imagens dos imóveis são meramente ilustrativas"
    x.photos = list(dict.fromkeys(urljoin(BASE, i["src"]) for i in soup.select("img[src]")
                                  if f"/imagem/imovel/{number}_" in i["src"]))[:6]
    return x


def scrape(client: Client) -> tuple[list[Listing], int, str]:
    # The catalogue page carries the token its own list request sends back, so it is never cached.
    page = client.get(f"{BASE}/catalogo", max_age_hours=0)
    token = re.search(r'id="_cppnp"[^>]*>([^<]*)<', page)
    if not token:
        raise RuntimeError(f"{NAME}: the catalogue page changed")
    listings, seen = [], 0
    for number in range(1, MAX_PAGES + 1):
        answer = json.loads(bank_fields.post(client, f"{BASE}/catalogo", {
            "pagina": number, "categorias": "", "tipoVenda": "", "tipoPagamento": "", "evolua": "",
            "localidade": "RJ||", "minimo": "", "maximo": "", "texto": "", "ordem": 0, "contento": 200,
            "cppnp": token.group(1)}))
        cards = parse_cards(answer.get("lista", ""))
        new = [x for x in cards if x.url not in {y.url for y in listings}]
        listings += new
        seen = int(answer.get("imoveis") or 0)
        if not new or len(listings) >= seen:
            break
    if not listings:
        raise RuntimeError(f"{NAME}: zero properties found. The site layout probably changed.")
    broken = 0
    for x in listings:
        try:
            parse_detail(client.get(x.url), x)
        except (Missing, ValueError):
            broken += 1
    if broken == len(listings):
        raise RuntimeError(f"{NAME}: no detail page could be read. The site layout probably changed.")
    warnings = []
    if len(listings) < seen:
        warnings.append(f"{seen - len(listings)} imóvel(is) da lista não lidos")
    if broken:
        warnings.append(f"{broken} página(s) de imóvel ilegíveis")
    return listings, len(listings), "; ".join(warnings)


SOURCES = {NAME: scrape}
