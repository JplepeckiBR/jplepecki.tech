"""Sindicato dos Leiloeiros do RJ: full auction notices (editais) from many auctioneers.

Uses the site's public search page. The notices are free text, so dates, address and
appraisal are extracted by pattern and left empty when unclear.
"""
import re
from datetime import date, timedelta

from bs4 import BeautifulSoup

from .. import geo, text
from ..models import Listing

NAME = "Sindicato dos Leiloeiros RJ"
BASE = "https://sindicatodosleiloeirosrj.com.br"
MAX_AGE_DAYS = 100  # older notices announce auctions that have already happened
MAX_PAGES = 25
MONTHS = ("janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto",
          "setembro", "outubro", "novembro", "dezembro")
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
    found = []
    t = text.norm(body)
    pattern = rf"\b(\d{{1,2}})(?:[./](\d{{1,2}})[./](\d{{4}})|\s+de\s+({'|'.join(MONTHS)})\s+de\s+(\d{{4}}))"
    for m in re.finditer(pattern, t):
        day, month, year, name, year2 = m.groups()
        month = int(month) if month else MONTHS.index(name) + 1
        try:
            iso = date(int(year or year2), month, int(day)).isoformat()
        except ValueError:
            continue
        hour = re.match(r"\D{0,30}?\b(\d{1,2})(?::|h(?:s)?:?)(\d{2})?", t[m.end():])
        if hour and int(hour.group(1)) < 24:
            iso += f" {int(hour.group(1)):02d}:{hour.group(2) or '00'}"
        found.append(iso)
    return found


def parse_notice(html: str, post: dict) -> Listing:
    soup = BeautifulSoup(html, "html.parser")
    node = soup.select_one(".post-content") or soup
    body = " ".join(node.get_text(" ", strip=True).split())
    title = post["title"]
    x = Listing(source=NAME, url=post["url"], title=title, edital_url=post["url"])

    street = re.search(r"(?:situad[oa]|localizad[oa])\s+(?:na|no|à|a)\s+((?:Rua|Avenida|Av\.|Estrada|Praça)"
                       r"[^;“”()]{3,70}?\d[\d.]*)", body, re.I)
    around = body[street.start():street.end() + 120] if street else ""
    x.address = street.group(1) if street else title
    # Court and auctioneer addresses appear all over a notice, so only trust the title
    # and the words around the property's own address.
    x.city, x.neighbourhood = geo.locate(x.address if street else "", title, around)
    x.description = body[:4000]
    named = [k for k in (text.kind(part) for part in re.split(r"\s+e\s+|[,+–-]", title, flags=re.I))
             if k in ("apartamento", "casa")]  # "SALA E APARTAMENTO" is still a home
    x.kind = named[0] if named else text.kind(title, around)
    x.occupancy = text.occupancy(title, body)

    values = [text.money(v) for v in
              re.findall(r"avalia(?:do|da|ção)[^R]{0,120}?(R\$\s*[\d.]+,\d{2})", body, re.I)]
    # Smaller amounts next to "avaliação" are fees or debts, not the property.
    x.appraisal = max((v for v in values if v and v >= 100_000), default=None)

    try:
        limit = (date.fromisoformat(post["published"]) + timedelta(days=240)).isoformat()
    except ValueError:
        limit = "9999"
    upcoming = sorted({d for d in dates_in(body) if post["published"] < d[:10] <= limit})
    by_day = {d[:10]: d for d in upcoming}
    days = sorted(by_day.values())
    if days:
        x.date_1 = days[0]
        x.date_2 = days[1] if len(days) > 1 else ""
    if re.search(r"\bju[ií]z", body, re.I):
        x.modality = "judicial"
    return x


def scrape(client) -> tuple[list[Listing], int]:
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
    listings = [parse_notice(client.get(p["url"], max_age_hours=168), p) for p in wanted]
    return [x for x in listings if not geo.outside_state(x.address, x.title)], len(posts)
