"""Sindicato dos Leiloeiros do RJ: full auction notices (editais) from many auctioneers.

Uses the site's public search page. The notices are free text, so dates, address and
appraisal are extracted by pattern and left empty when unclear.
"""
import re
from datetime import date, timedelta

from bs4 import BeautifulSoup

from .. import fields, geo, legal, text
from ..http import Missing
from ..models import Listing
from .common import finish, is_closed, keep

NAME = "Sindicato dos Leiloeiros RJ"
BASE = "https://sindicatodosleiloeirosrj.com.br"
MAX_AGE_DAYS = 100  # older notices announce auctions that have already happened
MAX_PAGES = 25
UNDATED_DAYS = 45
MONTHS = ("janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto",
          "setembro", "outubro", "novembro", "dezembro")
# Members listed at /associados/, to name the auctioneer of a notice.
AUCTIONEERS = """Alexandre Pereira da Costa|Alexandro da Silva Lacerda|Ana Lucia Gomes de Sá|Anderson Carneiro Pereira|
Andrea Rosa Costa|Antonio Ferreira|Bianca Soares Pais|Cristina Façanha|Daniel Elias Garcia|Daniele de Lima de Paula|
Danielle Haddad|Edgar de Carvalho|Fabiano Ayupp|Fabiola Porto Portella|Gustavo Pedro de Lima de Paula|
Gustavo Portella Lourenço|Irani Flores|Jonas Rymer|Juliana Araújo|Juliana Vettorazzo|Leandro Dias Brame|
Leonardo Schulmann|Luiz Tenorio de Paula|Maicon Rodrigues Itaboray|Marcela Cals|Mario Milton Bittencourt Ricart|
Mario Ricart|Mauricio Kronemberg|Mauricio Mariz|Mauro Marcello|Murilo Chaves|Norma Maria Machado|Paulo Botelho|
Paulo Augusto de Maria Botelho|Raul Barbosa|Roberto Haddad|Rodrigo da Silva Costa|Rodrigo Costa|
Rodrigo Lopes Portella|Rodrigo Portella|Rogério Menezes|Sandra Regina Sevidanes|Silas Barbosa Pereira|
Silvani Lopes Dias|Valdir dos Santos Teixeira|Valdir Teixeira"""
_AUCTIONEERS = {text.norm(n): n for n in (p.strip() for p in AUCTIONEERS.split("|"))}


def auctioneer(body: str) -> str:
    """The first member named in the notice."""
    t = text.norm(body)
    hits = [(t.find(k), v) for k, v in _AUCTIONEERS.items() if k in t]
    return min(hits)[1] if hits else ""


_PROPERTY = re.compile(r"\b(apartamentos?|apto|cobertura|casas?|mansao|imove(l|is)|flat|unidade|residencia|terrenos?|sala|loja|predio|galpao|sitio|fazenda)\b")


def parse_search(html: str) -> list[dict]:
    posts = []
    for art in BeautifulSoup(html, "html.parser").select("article.type-editais"):
        link = art.select_one("h2 a[href]")
        stamp = art.select_one(".updated")
        if link:
            posts.append({"url": link["href"], "title": link.get_text(" ", strip=True),
                          "published": stamp.get_text(strip=True)[:10] if stamp else ""})
    return posts


def dates_in(body: str) -> list[str]:
    """All full dates in the notice, as 'YYYY-MM-DD HH:MM' or 'YYYY-MM-DD'."""
    return [iso for iso, _ in _dates(text.norm(body))]


def _dates(t: str) -> list[tuple[str, int]]:
    """(date, position) pairs in normalised text. Notices write "25 /01/2027", "22.02.2027 as 12hs:20min"."""
    found = []
    pattern = rf"\b(\d{{1,2}})(?:\s?[./]\s?(\d{{1,2}})\s?[./]\s?(\d{{4}})|[o°º]?\s+de\s+({'|'.join(MONTHS)})\s+de\s+(\d{{4}}))"
    for m in re.finditer(pattern, t):
        day, month, year, name, year2 = m.groups()
        month = int(month) if month else MONTHS.index(name) + 1
        try:
            iso = date(int(year or year2), month, int(day)).isoformat()
        except ValueError:
            continue
        hour = re.match(r"\D{0,30}?\b(\d{1,2})\s?(?::|,|h(?:s|oras)?\.?\s?:?)\s?(\d{2})?", t[m.end():])
        if hour and int(hour.group(1)) < 24:
            iso += f" {int(hour.group(1)):02d}:{hour.group(2) or '00'}"
        found.append((iso, m.start()))
    return found


_AUCTION = re.compile(r"leilao|praca|\bdia\b|encerr|abertura|pregao|hasta")


def misprinted_and_past(body: str, published: str, today: date) -> bool:
    """"no dia 14.12.202": the year is unreadable, yet every such day since publication has gone by."""
    t = text.norm(body)
    days = []
    for m in re.finditer(r"\b(\d{1,2}) ?[./] ?(\d{1,2}) ?[./] ?20\d?(?!\d)", t):
        if not (published and _AUCTION.search(t[max(0, m.start() - 90):m.start()])):
            continue
        try:
            start = date.fromisoformat(published)
            day = date(start.year, int(m.group(2)), int(m.group(1)))
            days.append(day if day >= start else day.replace(year=start.year + 1))
        except ValueError:
            continue
    return bool(days) and max(days) < today


def auction_dates(body: str, published: str) -> list[str]:
    """Dates announced for the auction itself: after publication and next to auction wording."""
    t = text.norm(body)
    try:
        limit = (date.fromisoformat(published) + timedelta(days=240)).isoformat()
    except ValueError:
        published, limit = "", "9999"
    by_day: dict[str, str] = {}
    for iso, at in _dates(t):
        if published <= iso[:10] <= limit and _AUCTION.search(t[max(0, at - 90):at]):
            if len(iso) > len(by_day.get(iso[:10], "")):
                by_day[iso[:10]] = iso
    return sorted(by_day.values())


_APPRAISAL = re.compile(
    r"(?:\bavalio(?:-o)?\b|\bavaliad[oa]s?\b|\batribuo\b|valor\s+atribu[íi]do|\batribu[íi]do\s+ao\s+(?:im[óo]vel|bem)\b|valor\s+d[ea]\s+avalia[çc][ãa]o|\bavalia[çc][ãa]o(?:\s+do\s+(?:im[óo]vel|bem))?\s*:|"
    r"resultado\s+da\s+avalia)(?:(?!execu[çc]|d[ée]bito|d[íi]vida)[^$]){0,170}?R\$\s*(\d[\d.]*(?:,\d{2})?)", re.I)
_STREET = re.compile(r"\b(?:Rua|Avenida|Av\.|Estrada|Estr\.|Praça|Travessa|Alameda|Praia)\s+[^;:“”()$]{3,70}?"
                     r"(?:,\s*)?(?:n[º°.]{0,2}\s*|número\s+)?\b\d[\d.]*"
                     r"(?:\s*[,–-]\s*(?:apartamento|apto\.?|sala|loja|bloco|casa|lote|quadra|unidade)\s*(?:n[º°.]{0,2}\s*)?(?:\d{1,2}\.\d{3}|\w{1,5}))*",
                     re.I)
# Words before a street that make it a court's or an office's address.
_NOT_THE_PROPERTY = re.compile(r"f[óo]rum|vara|cart[óo]rio|escrit[óo]rio|leiloeir|sede|domic[íi]li|resident|comarca|"
                               r"ju[íi]z|tribunal|CEP\s*:?\s*[\d.-]+\W*$", re.I)


def streets(body: str) -> list[re.Match]:
    return [m for m in _STREET.finditer(body)
            if not _NOT_THE_PROPERTY.search(body[max(0, m.start() - 60):m.start()])
            and not re.match(r"[.,\d]*\s*m[²2]", body[m.end():], re.I)  # "Av. Atlântica - 500m²" has no number
            and not re.search(r"Erasmo Braga|Visconde de Sepetiba", m.group(0), re.I)]


def split_properties(body: str) -> list[tuple[int, int, float]]:
    """(start, end, appraisal) for each property: a new one has its own valuation and its own street."""
    found: list[tuple[int, int, float]] = []  # (end of the valuation, start of the property, value)
    for m in _APPRAISAL.finditer(body):
        value = text.money("R$ " + m.group(1))
        if not value or value < 30_000:  # fees and debts, not a property
            continue
        if not found:
            found.append((m.end(), 0, value))
            continue
        end, _, last = found[-1]
        between = streets(body[end:m.start()])
        first = streets(body[:end])
        here = text.norm(between[-1].group(0)) if between else ""
        if abs(value - last) > 0.05 * last and here and here not in {text.norm(s.group(0)) for s in first}:
            found.append((m.end(), end + between[-1].start(), value))
    if not found:
        return []
    starts = [f[1] for f in found] + [len(body)]
    return [(starts[i], starts[i + 1], found[i][2]) for i in range(len(found))]


_FLOOR = re.compile(
    r"(?P<full>(?:acima|igual\s+ou\s+superior|superior|igual)\s+(?:ao?\s+)?(?:valor\s+)?(?:d[aeo]s?\s+)?(?:valor\s+d[ae]\s+)?"
    r"avalia|pel[oa]\s+(?:valor\s+da\s+)?avalia[çc][ãa]o|"
    r"a\s+partir\s+d[oe]\s+valor\s+d[ae]\s+avalia)|"
    r"(?:a\s+partir\s+de|inferior\s+a|superior\s+a|m[íi]nimo\s+de)\s+(?P<pct>\d{2})\s*%\s*(?:\([^)]{0,40}\)\s*)?"
    r"(?:do\s+(?:valor\s+)?)?(?:d[ea]\s+(?:sua\s+|cada\s+)?)?(?:valor\s+d[ae]\s+)?avalia", re.I)


def minimums(body: str, appraisal: float | None) -> tuple[float | None, float | None, set[str]]:
    """(first round, second round, which of the two were computed from the valuation)."""
    def stated(n: str, word: str) -> float | None:
        m = re.search(rf"(?:{n}[º°o]?|{word})\s*(?:p[úu]blico\s+)?(?:leil[ãa]o|pra[çc]a)[^.;$]{{0,140}}?"
                      r"(?:lance\s+(?:m[íi]nimo|inicial)|valor\s+m[íi]nimo|lance\s+a\s+partir\s+de)[^.;$]{0,40}R\$\s*"
                      r"(\d[\d.]*,\d{2})", body, re.I)
        return text.money("R$ " + m.group(1)) if m else None

    prices = [stated("1", "primeiro"), stated("2", "segundo")]
    computed: set[str] = set()
    if appraisal:
        floors: list[tuple[int, int]] = []  # (percent of the valuation, position), in the order announced
        for m in _FLOOR.finditer(body):
            value = 100 if m.group("full") else int(m.group("pct"))
            if not floors or value < floors[-1][0]:
                floors.append((value, m.start()))
        first = next((f for f, _ in floors if f == 100), None)
        second = next((f for f, _ in floors if f < 100), None)
        if len(floors) > 1:
            first, second = floors[0][0], floors[1][0]
        elif floors and floors[0][0] < 100:
            # "a partir de 80% da avaliação, ou no dia ..." is the floor of the first round.
            later = re.search(r"ou\s+no\s+dia", body, re.I)
            if later and floors[0][1] < later.start():
                first, second = floors[0][0], None
        # A floor named as the "preço vil" applies to the second round; with none, CPC art. 891 says half.
        vil = re.search(r"pre[çc]o\s+vil[^)]{0,60}?(\d{2})\s*%", body, re.I)
        if not second and vil:
            second = int(vil.group(1))
        elif not second and re.search(r"pre[çc]o\s+vil.{0,60}891|891.{0,60}pre[çc]o\s+vil", body, re.I):
            second = 50
        for i, share in enumerate((first, second)):
            if not prices[i] and share:
                prices[i] = round(appraisal * share / 100, 2)
                if share < 100:
                    computed.add(f"price_{i + 1}")
    return prices[0], prices[1], computed


def parse_notice(html: str, post: dict, today: date | None = None) -> list[Listing]:
    """One listing per property in the notice."""
    soup = BeautifulSoup(html, "html.parser")
    node = soup.select_one(".post-content") or soup
    body = " ".join(node.get_text(" ", strip=True).split())
    # "R$180,000,00" is a typing slip for R$180.000,00.
    body = re.sub(r"R\$\s*\d{1,3}(?:,\d{3})+,\d{2}\b", lambda m: m.group(0)[:-3].replace(",", ".") + m.group(0)[-3:], body)
    title = post["title"]
    parts = split_properties(body) or [(0, len(body), None)]
    days = auction_dates(body, post["published"])
    today = today or date.today()
    listings = []
    for n, (start, end, appraisal) in enumerate(parts):
        segment = body[start:end] if len(parts) > 1 else body
        url = post["url"] + (f"#{n + 1}" if len(parts) > 1 else "")
        x = Listing(source=NAME, url=url, title=title, edital_url=post["url"])
        street = next((m for m in streets(segment)), None)
        situated = re.search(r"(?:situad[oa]|localizad[oa])\s+(?:na|no|à|a)\s+", segment, re.I)
        if situated:
            street = next((m for m in streets(segment) if 0 <= m.start() - situated.end() < 40), street)
        in_title = streets(title) if len(parts) == 1 else []
        around = segment[max(0, street.start() - 100):street.end() + 150] if street else ""
        x.address = in_title[0].group(0) if in_title else street.group(0) if street else title
        # Court and auctioneer addresses appear all over a notice, so only trust the title
        # and the words around the property's own address.
        heading = title if len(parts) == 1 else ""
        x.city, x.neighbourhood = geo.locate(x.address if street else "", heading, around)
        if not (x.city or x.neighbourhood):
            x.city, x.neighbourhood = geo.locate("", title)
        x.description = segment
        if len(parts) == 1:
            named = [k for k in (text.kind(part) for part in re.split(r"\s+e\s+|[,+–-]", title, flags=re.I))
                     if k in ("apartamento", "casa")]  # "SALA E APARTAMENTO" is still a home
            x.kind = named[0] if named else text.kind(title, around)
            if re.search(r"(?i)\bapartamentos e lojas\b|\blojas e apartamentos\b", title):
                x.kind = "comercial"  # a block of shops and flats, sold as one
        else:
            x.kind = text.kind(x.address, segment[:600])
            x.title = f"{x.kind.title()} - {x.neighbourhood or x.city}".strip(" -")
        x.occupancy = text.occupancy(heading, segment)
        # "a metade ... 1/2 a R$ 90.000,00": the part on sale is appraised for that, not for the whole.
        share = fields.share_on_sale(segment)
        part = appraisal * share / 100 if share and appraisal else None
        if part and any(abs(text.money(m) - part) < 1 for m in re.findall(
                r"(?i)(?:1/[2-8]|metade)\s*(?:a|em|=)\s*(R\$\s*[\d.]+,\d\d)", segment)):
            appraisal = part
        x.appraisal = appraisal
        x.price_1, x.price_2, computed = minimums(body if len(parts) == 1 else segment + " " + body[-6000:], appraisal)
        x.origin |= dict.fromkeys(computed, "calculado")
        if days:
            x.date_1 = days[0]
            x.date_2 = days[1] if len(days) > 1 else ""
        elif post["published"] and post["published"] < (today - timedelta(days=UNDATED_DAYS)).isoformat():
            x.closed = True  # an undated notice this old has certainly had its auction
        x.closed = x.closed or not days and misprinted_and_past(body, post["published"], today)
        if re.search(r"\bju[ií]z", body, re.I):
            x.modality = "judicial"
        x.auctioneer = auctioneer(body)
        x.closed = bool(x.closed or is_closed(title))
        x.edital_url = post["url"]
        # Terms of sale and court data are shared by every property in the notice.
        finish(x, title if len(parts) == 1 else x.address, segment)
        if pair := legal.restated(text.norm(segment)):
            legal.restate(x, *pair)
        if len(parts) > 1:
            x.commission = x.commission or fields.commission(body)
            x.case_number = x.case_number or fields.case_number(body)
        listings.append(x)
    return listings


def scrape(client) -> tuple[list[Listing], int, str]:
    cutoff = (date.today() - timedelta(days=MAX_AGE_DAYS)).isoformat()
    posts = {}
    for page in range(1, MAX_PAGES + 1):
        found = parse_search(client.get(f"{BASE}/editais/" + (f"page/{page}/" if page > 1 else "")))
        recent = [p for p in found if p["published"] >= cutoff]
        posts.update({p["url"]: p for p in recent})
        if not recent or len(recent) < len(found):
            break
    if not posts:
        raise RuntimeError(f"{NAME}: zero notices found. The site layout probably changed.")
    wanted = [p for p in posts.values() if _PROPERTY.search(text.norm(p["title"]))]
    # A published notice rarely changes, so keep it for a week.
    listings, missing = [], 0
    for p in wanted:
        try:
            found = parse_notice(client.get(p["url"], max_age_hours=168), p)
        except Missing:
            missing += 1
            continue
        listings += [x for x in found if keep(x) and not geo.outside_state(x.address, x.title)]
    return listings, len(posts) - missing, ""


SOURCES = {NAME: scrape}
