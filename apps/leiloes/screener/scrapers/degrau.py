"""Auctioneer sites on the "Degrau Publicidade" platform.

Three public sources per site, as the pages themselves use them:
- /sitemap.xml lists every lot with its state, city, neighbourhood and postcode;
- POST /ApiEngine/GetRealTime (no login, no token) gives the rounds, minimum bids and status that
  the lot page only fills in with JavaScript. The reply also carries bidders' nicknames, which are
  never read or stored: only the keys in `_KEEP` survive;
- the lot page gives the description, the documents and the street.
The POST goes through the same Client, so robots.txt and the per-host delay apply to it too.
"""
import json
import hashlib
import re
import time
from datetime import date, timedelta
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from .. import fields, geo, sfi, text
from ..http import Blocked, Missing
from ..models import Listing
from .common import PAST_DAYS, finish, illustrative, is_closed, keep, photos, plain

# name: home page. wsleiloes.com.br redirects to pwleiloes.com.br.
SITES = {
    "Franco Leilões": "https://www.francoleiloes.com.br",
    "Portal Bayit": "https://www.portalbayit.com.br",
    "PW Leilões": "https://www.pwleiloes.com.br",
    "Silva Leilões": "https://www.silvaleiloes.com.br",
    "Destak Leilões": "https://www.destakleiloes.com.br",
    "Teles Leilões": "https://www.telesleiloes.com.br",
    "Erika Maciel Leiloeira": "https://www.leiloeiraerikamaciel.com.br",
}
BATCH = 40
_KEEP = ("StatusLote", "Lote_SubStatus", "StatusLeilao", "IsJudicial", "IsExtraJudicial", "IsVendaDireta",
         "QtdPracas", "PracaAtual", "ValorAvaliacao", "Comissao",
         *(f"{p}{n}Praca" for p in ("DataHoraAbertura", "DataHoraEncerramento", "ValorMinimoLance")
           for n in ("Primeira", "Segunda", "Terceira")))
# Registry descriptions list who owns the plots next door, without any word fields.py treats as personal.
_NEIGHBOURS = re.compile(r"sucessor|confront|confinant|divisa|limita|pertencente|propriedade d", re.I)
_NOT_PROPERTY = re.compile(r"\b(veiculo|placa|chassi|renavam|motocicleta|caminhao|sucata)\b")


def without_neighbours(x: Listing) -> Listing:
    """Drop the sentences of the public description that may name the neighbours."""
    x.description = ". ".join(s for s in x.description.split(". ") if not _NEIGHBOURS.search(s))
    return x


def parse_sitemap(xml: str) -> tuple[int, list[dict]]:
    """(lots on the whole site, the ones in Rio de Janeiro state)."""
    soup = BeautifulSoup(xml, "html.parser")
    nodes = soup.find_all("listing")
    out = []
    for node in nodes:
        def value(tag, **attrs):
            found = node.find(tag, attrs=attrs) if attrs else node.find(tag)
            return found.get_text(strip=True) if found else ""

        if value("component", name="region") not in ("Rio de Janeiro", "RJ"):
            continue
        url = next((u.get_text(strip=True) for u in node.find_all("url") if "/lote/" in u.get_text()), "")
        ident = value("home_listing_id")
        if not url or not ident.isdigit():
            continue
        out.append({"id": int(ident), "url": url, "name": value("name"),
                    "city": value("component", name="city"), "neighbourhood": value("neighborhood"),
                    "cep": re.sub(r"\D", "", value("component", name="postal_code")),
                    "last": max(value("start_date")[:10], value("end_date")[:10])})
    return len(nodes), out


def public_state(reply: dict) -> dict[int, dict]:
    """The lot facts in a GetRealTime reply, without anything about bidders."""
    out = {}
    for lot in reply.get("Lotes") or []:
        live = (lot.get("GetLoteRealTime") or [{}])[0]
        out[int(lot["ID_Leiloes_Lote"])] = {k: live.get(k) for k in _KEEP}
    return out


def _post(client, url: str, ids: list[int]) -> dict[int, dict]:
    key = hashlib.sha256(f"POST {url} {ids}".encode()).hexdigest()[:24]
    path = client.cache / f"{key}.json"
    if path.exists() and time.time() - path.stat().st_mtime < client.max_age:
        return {int(k): v for k, v in json.loads(path.read_text(encoding="utf-8")).items()}
    if not client._allowed(url):
        raise Blocked(f"robots.txt disallows {url}")
    host = urlsplit(url).netloc
    wait = client._last.get(host, 0) + client.delay - time.monotonic()
    if wait > 0:
        time.sleep(wait)
    try:
        r = client.http.post(url, json={"IDs_Leiloes_Lote": ids, "IsLances": False})
    finally:
        client._last[host] = time.monotonic()
    if r.status_code in (401, 403, 429):
        raise Blocked(f"HTTP {r.status_code} at {url}")
    r.raise_for_status()
    out = public_state(r.json())
    path.write_text(json.dumps(out), encoding="utf-8")
    return out


def _when(value) -> str:
    """"2027-01-19T10:00:00" -> "2027-01-19 10:00"; the platform writes 1900 for "no date"."""
    s = str(value or "")
    return s[:16].replace("T", " ") if s >= "2000" else ""


def _money(value) -> float | None:
    return round(float(value), 2) if value and value > 0 else None


def auction_code(html: str) -> tuple[str, str]:
    """(Caixa's property number, lot number) from "Cód do leilão: CEF0058/0226/303 - 8787722261059" or
    "02483/LOTE 260"; "" for whichever the site does not print."""
    node = BeautifulSoup(html, "html.parser").select_one(".dg-lote-titulo .dg-lote-nome-titulo-codigo")
    code = plain(node)
    number = re.search(r"\bCEF\S*\s*-\s*(\d{7,14})$", code)
    lot = re.search(r"\bLOTE\s*0*(\d+)$", code)
    return sfi.ref(number.group(1)) if number else "", lot.group(1) if lot else ""


def parse_detail(html: str, entry: dict, state: dict, source: str) -> Listing | None:
    """None when the lot is not a property."""
    soup = BeautifulSoup(html, "html.parser")
    body = soup.select_one(".dg-lote-descricao-txt")
    # Caixa writes "qts", "Matrícula: 123" and "quitados pelo adquirente", none of which fields.py reads.
    full = re.sub(r"\bqts\b", "quartos", plain(body) if body else "", flags=re.I)
    full = re.sub(r", qt,", ", 1 quarto,", full, flags=re.I)
    full = re.sub(r"\b(matr[íi]cula)\s*:", r"\1 nº", full, flags=re.I)
    full = re.sub(r"quitados exclusivamente pelo (adquirente|arrematante)", r"por conta do \1", full, flags=re.I)
    title = plain(soup.select_one(".dg-lote-titulo .dg-lote-nome")) or entry["name"]
    flat = text.norm(f"{title} {full[:300]}")
    if _NOT_PROPERTY.search(flat):
        return None

    x = Listing(source=source, url=entry["url"], title=title, auctioneer=source)
    x.bank_ref = auction_code(html)[0]
    # The payment section is boilerplate about every property of the seller (it mentions financing and
    # FGTS in general), so only the description before it and the conditions after it are read.
    head = re.split(r"FORMAS DE PAGAMENTO", full)[0]
    conditions = full[full.rindex("CONDIÇÕES"):] if "CONDIÇÕES" in full[len(head):] else ""
    street = plain(soup.select_one(".dg-lote-local-endereco"))
    x.address = street or title
    x.city = geo.canonical_city(entry["city"]) if entry["city"] else ""
    # "Belford Roxo/RJ - ..." heads the lot; the city field beside the map is sometimes left at Rio de Janeiro.
    if (headed := re.match(r"\s*([^/|]+?)\s*/\s*RJ\b", title)) and (named := geo.canonical_city(headed[1])):
        x.city = named
    x.neighbourhood = geo.canonical_bairro(entry["neighbourhood"]) if entry["neighbourhood"] else ""
    x.cep = entry["cep"] if len(entry["cep"]) == 8 and not entry["cep"].endswith("000000") else ""  # city-wide code
    stated = re.search(r"ENDEREÇO (.*?)(?: DESCRIÇÃO|$)", head)
    unit = stated.group(1) if stated else head[:200]
    x.complement = fields.complement(re.sub(r"\bBL\b(?!\.)", "Bloco", unit, flags=re.I))
    x.description = head.split("DESCRIÇÃO DO IMÓVEL")[-1].strip()
    x.kind = text.kind(title, x.description)
    # "Terreno de 359m² | Constr. de 2.490m²" is a building on its plot.
    if built := re.search(r"\bconstr\w*\.? de ([\d.,]+)\s*m²", title, re.I):
        x.area_total = fields.number(built.group(1)) or None
        if x.kind == "terreno":
            x.kind = "comercial"
    x.occupancy = text.occupancy(title, head, conditions)

    x.appraisal = _money(state["ValorAvaliacao"])
    x.commission = _money(state["Comissao"])
    rounds = [(_when(state[f"DataHoraEncerramento{n}Praca"]) or _when(state[f"DataHoraAbertura{n}Praca"]),
               _money(state[f"ValorMinimoLance{n}Praca"])) for n in ("Primeira", "Segunda", "Terceira")]
    rounds = rounds[:state["QtdPracas"] or 1]
    if state["PracaAtual"] == 3 and len(rounds) == 3:  # the model holds two rounds: keep the live ones
        rounds = rounds[1:]
    x.date_1, x.price_1 = rounds[0]
    if len(rounds) > 1:
        x.date_2, x.price_2 = rounds[1]
    # The platform's own names: DataHoraAbertura<n>Praca opens a round, DataHoraEncerramento<n>Praca closes it.
    opens = [_when(state[f"DataHoraAbertura{n}Praca"]) if state[f"DataHoraEncerramento{n}Praca"] else ""
             for n in ("Primeira", "Segunda", "Terceira")][:state["QtdPracas"] or 1]
    if state["PracaAtual"] == 3 and len(opens) == 3:
        opens = opens[1:]
    x.start_1, x.start_2 = (opens + ["", ""])[:2]
    x.direct_sale = int(bool(state["IsVendaDireta"]))
    if x.direct_sale and x.date_1.endswith("-12-31 23:59"):
        x.date_1 = ""  # the platform's "no deadline"
    if state["IsJudicial"]:
        x.modality = "judicial"
    elif state["IsExtraJudicial"]:
        x.modality = "extrajudicial"
    elif re.search(r"\bVara:\s*\S", plain(soup.select_one(".dg-lote-descricao-info"))):  # the lot names its court
        x.modality = "judicial"
    elif re.search(r"9\.?514|\bextrajudicial\b", full, re.I):
        x.modality = "extrajudicial"
    x.closed = is_closed(f"{state['StatusLote']} {state['Lote_SubStatus']}")

    # The auction's name in the address often says who is selling ("leilao-banco-inter-...").
    auction = entry["url"].split("/lote/")[-1].split("/")[0].replace("-", " ")
    x.seller = fields.seller(f"comitente: {auction}")
    x.case_number = fields.case_number(plain(soup.select_one(".dg-lote-processo")))

    for item in soup.select(".dg-lote-documentos li"):
        link = item.select_one('a[href^="http"]')
        if not link or not link["href"].lower().endswith(".pdf"):  # some entries point to an empty viewer
            continue
        label = text.norm(plain(item))
        if label.startswith("edital") and not x.edital_url:
            x.edital_url = link["href"]
        elif re.search(r"\brgi\b|matricula|onus reais", label) and not x.registry_url:
            x.registry_url = link["href"]
    if not x.registry_url and body:  # Caixa lots link the registry inside the description
        x.registry_url = next((a["href"] for a in body.select('a[href^="http"]') if "/matricula/" in a["href"]), "")
    x.photos = photos(a.get("href") for a in soup.select("a.jsLoteImgItem")
                      if "semfoto" not in a.get("href", "").lower())
    x.photos_illustrative = illustrative(plain(soup))
    # The live service that sets the minimums can carry another valuation than the page's own text.
    shown = re.search(r"Avalia[çc][ãa]o:\s*R\$\s*([\d.]+,\d{2})", plain(soup))
    if shown and x.appraisal and abs(fields.number(shown.group(1)) - x.appraisal) > 0.001 * x.appraisal:
        x.flags.append("preco_divergente")
    return without_neighbours(finish(x, head, conditions, title))


def scrape(client, source: str) -> tuple[list[Listing], int, str]:
    base = SITES[source]
    sitemap = client.get(f"{base}/sitemap.xml")
    if "<listings" not in sitemap:  # an empty list is normal for a small auctioneer between auctions
        raise RuntimeError(f"{source}: the sitemap is not the lot list. The site layout probably changed.")
    total, entries = parse_sitemap(sitemap)
    # Old lots stay in the sitemap long after their pages are gone.
    cutoff = (date.today() - timedelta(days=PAST_DAYS)).isoformat()
    entries = [e for e in entries if not e["last"] or e["last"] >= cutoff]
    state: dict[int, dict] = {}
    ids = [e["id"] for e in entries]
    for i in range(0, len(ids), BATCH):
        state.update(_post(client, f"{base}/ApiEngine/GetRealTime", ids[i:i + BATCH]))
    if entries and not state:
        raise RuntimeError(f"{source}: no lot state came back. The platform probably changed.")

    found, read, broken = [], 0, 0
    notices: dict[str, list] = {}
    for e in entries:
        if e["id"] not in state:
            continue
        try:
            html = client.get(e["url"])
        except Missing:
            continue
        if 'class="dg-lote-' not in html:
            broken += 1
            continue
        read += 1
        x = parse_detail(html, e, state[e["id"]], source)
        if x and keep(x) and not geo.outside_state(x.address, x.title):
            found.append(x)
            # A Caixa lot without the property number: the notice's table has it, under the same lot.
            if x.seller == "Caixa" and not x.bank_ref and x.edital_url and (lot := auction_code(html)[1]):
                if x.edital_url not in notices:
                    notices[x.edital_url] = sfi.read(client, x.edital_url)
                if row := sfi.find(notices[x.edital_url], x.matricula, lot):
                    sfi.apply(x, row)
    if broken and not read:
        raise RuntimeError(f"{source}: no lot page could be read. The site layout probably changed.")
    return found, read, f"{broken} lote(s) ilegíveis" if broken else ""


SOURCES = {name: (lambda client, name=name: scrape(client, name)) for name in SITES}
