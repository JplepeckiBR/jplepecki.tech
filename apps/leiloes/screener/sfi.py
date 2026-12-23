"""The table of properties in a Caixa "Leilão SFI" notice (Lei 9.514), one row per lot.

Auctioneers that sell Caixa's repossessed flats publish this notice; their own pages often leave out
the address, and sometimes Caixa's property number, which is the `hdnimovel` of the CSV's link and so
the one sure way to tell that two listings are one property. The text is read by word position
(`pdftotext -tsv`), because the columns are too narrow for the plain text layout to keep apart. The
notice lists properties only: no buyer's or debtor's name is in the table.
"""
import logging
import re
import shutil
import subprocess
import tempfile
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from . import documents, fields, geo, text
from .models import Listing

log = logging.getLogger(__name__)

_MONEY = re.compile(r"\d{1,3}(?:\.\d{3})*,\d{2}")
_END_OF_BLOCK = ("ESTADO:", "CIDADE:", "EMPREENDIMENTO")
_MONTHS = ("janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
           "novembro", "dezembro")
_DATE = re.compile(r"\b([12])[º°o] leilao - data e horario: (\d{1,2}) de (\w+) de (\d{4}), as (\d{1,2})[:h](\d{2})")


@dataclass
class Row:
    lot: str
    number: str  # Caixa's property number, without leading zeros
    state: str
    city: str
    address: str
    neighbourhood: str
    description: str
    price_1: float
    price_2: float
    appraisal: float
    date_1: str = ""
    date_2: str = ""


def ref(number: str) -> str:
    return re.sub(r"\D", "", number or "").lstrip("0")


def _money(s: str) -> float:
    return float(s.replace(".", "").replace(",", "."))


def _lines(tsv: str):
    """(page, words from left to right as (left, right, text)) for each printed line."""
    pages: dict[int, list] = {}
    for line in tsv.splitlines():
        p = line.split("\t")
        if len(p) < 12 or p[0] != "5":
            continue
        left, top, width = float(p[6]), float(p[7]), float(p[8])
        pages.setdefault(int(p[1]), []).append((top, left, left + width, p[11]))
    for page, words in sorted(pages.items()):
        line, last = [], None
        for top, left, right, word in sorted(words):
            if last is not None and top - last > 3:
                yield page, sorted(line)
                line = []
            line.append((left, right, word))
            last = top
        if line:
            yield page, sorted(line)


def _starts_row(words) -> int | None:
    """The position of the property number when this line opens a lot."""
    if not words or words[0][0] > 60 or not words[0][2].isdigit():
        return None
    return next((i for i, (left, _, w) in enumerate(words)
                 if 300 < left < 380 and w.isdigit() and 7 <= len(w) <= 14
                 and len([x for x in words[i + 1:] if _MONEY.fullmatch(x[2])]) >= 3), None)


def _row(block: list, state: str, city: str) -> Row | None:
    first = block[0]
    at = _starts_row(first)
    number_x = first[at][0]
    values = [_money(w) for _, _, w in first[at + 1:] if _MONEY.fullmatch(w)][:3]
    # Every line of the description starts at the same point, which no other column does.
    lefts = Counter(round(left) for line in block for left, _, _ in line if 225 < left < 305)
    if not lefts:
        return None
    description_x = lefts.most_common(1)[0][0] - 1
    before = [w for w in first[1:] if w[0] < description_x]
    address_x = next((left for left, _, _ in before if left > 115), None)
    if address_x is None:
        return None
    # The neighbourhood is the last run of words before the description.
    hood_x = next((b[0] for a, b in reversed(list(zip(before, before[1:])))
                   if b[0] > address_x + 40 and b[0] - a[1] > 4), description_x)

    def column(low, high):
        return " ".join(w for line in block for left, _, w in line if low <= left < high)

    # A column's lines do not start at exactly the same point, so the edges have some slack.
    return Row(lot=first[0][2], number=ref(first[at][2]), state=state, city=city,
               address=column(address_x - 6, hood_x - 3), neighbourhood=column(hood_x - 3, description_x),
               description=column(description_x, number_x - 3), price_1=values[0], price_2=values[1],
               appraisal=values[2])


def parse(tsv: str) -> list[Row]:
    rows, block, state, city = [], [], "", ""
    footer = 0

    def close():
        if block:
            if row := _row(block, state, city):
                rows.append(row)
            block.clear()

    for page, words in _lines(tsv):
        if page == footer or not words:
            continue
        head = words[0][2]
        if head == "Alô":  # the bank's contact box ends each page
            footer = page
        elif head in _END_OF_BLOCK:
            close()
            rest = " ".join(w for _, _, w in words[1:])
            state = rest if head == "ESTADO:" else state
            city = rest if head == "CIDADE:" else city
        elif _starts_row(words) is not None:
            close()
            block.append(words)
        elif words[0][0] < 60:  # running text: the table is over
            close()
        elif block and words[0][0] > 62 and not _is_page_header(words):
            block.append(words)
    close()
    start = text.norm(" ".join(w for page, words in _lines(tsv) if page <= 2 for _, _, w in words))
    dates = {}
    for n, day, month, year, hour, minute in _DATE.findall(start):
        if month in _MONTHS:
            dates.setdefault(n, f"{year}-{_MONTHS.index(month) + 1:02d}-{int(day):02d} {int(hour):02d}:{minute}")
    for row in rows:
        row.date_1, row.date_2 = dates.get("1", ""), dates.get("2", "")
    return rows


def _is_page_header(words) -> bool:
    line = " ".join(w for _, _, w in words)
    return line.startswith(("Edital de Leilão", "Fiduciária em garantia", "Alienação Fiduciária", "Grau de sigilo",
                            "#Público"))


def read(client, url: str) -> list[Row]:
    """The rows of the notice at `url`; [] when it cannot be read or is not such a notice."""
    if not url or not shutil.which("pdftotext"):
        return []
    try:
        data = documents.get_bytes(client, url)
        if not data.startswith(b"%PDF"):
            return []
        with tempfile.TemporaryDirectory(prefix="leiloes-sfi-") as tmp:
            pdf = Path(tmp) / "notice.pdf"
            pdf.write_bytes(data)
            out = subprocess.run(["pdftotext", "-tsv", "-enc", "UTF-8", str(pdf), "-"], capture_output=True,
                                 text=True, timeout=120, check=True).stdout
        return parse(out)
    except Exception as e:  # the listings stand without the notice
        log.warning("Caixa notice %s not read: %s", url, type(e).__name__)
        return []


def find(rows: list[Row], matricula: str, lot: str = "") -> Row | None:
    """The row of one lot: by matrícula, and by lot number where several rows share one."""
    wanted = ref(matricula)
    if not wanted:
        return None
    same = [r for r in rows if ref(_first(r"MATR[ÍI]CULA:\s*([\d.\s]*\d)", r.description)) == wanted]
    if len(same) > 1:
        same = [r for r in same if r.lot == lot]
    return same[0] if len(same) == 1 and (not lot or same[0].lot == lot) else None


def _first(pattern: str, s: str) -> str:
    m = re.search(pattern, s, re.I)
    return m.group(1) if m else ""


def _area(description: str, label: str) -> float | None:
    value = _first(rf"(\d[\d.]*(?:,\d+)?)\s*M2 DE ÁREA (?:{label})", description)
    return float(value.replace(".", "").replace(",", ".")) or None if value else None


def apply(x: Listing, row: Row) -> None:
    """Fill a listing from its row. The auctioneer's own figures, where it gives them, stay."""
    d = row.description
    x.bank_ref = row.number
    address = " ".join(row.address.split()).rstrip(" ,.")
    # The end of a long development name can spill into the address column: "III ESTRADA DO CAMPINHO".
    address = re.sub(r"^\S{1,5} (?=(?:RUA|AVENIDA|ESTRADA|TRAVESSA|ALAMEDA|RODOVIA|PRAÇA) )", "", address)
    if not x.address:
        x.address = address
        x.complement = x.complement or fields.complement(re.sub(r"\bBL\b\.?", "Bloco", address))
    if not x.neighbourhood:
        broken = row.neighbourhood  # a long name is split between two lines: "BONSUCES SO"
        joined = geo.canonical_bairro(broken.replace(" ", ""))
        known = text.norm(broken.replace(" ", "")) in geo._BAIRROS
        x.neighbourhood = joined if known else geo.canonical_bairro(broken)
    x.area_private = x.area_private or _area(d, "PRIVA(?:TI| )VA")
    x.area_total = x.area_total or _area(d, "TOTAL")
    x.area_land = x.area_land or _area(d, "DO TERRENO")
    if x.bedrooms is None and (n := _first(r"\b(\d+)\s*QTS?\b", d) or ("1" if re.search(r"[,.] QT\b", d) else "")):
        x.bedrooms = int(n)
    if x.parking is None and (n := _first(r"\b(\d+) VAGAS? DE GARAGEM", d)):
        x.parking = int(n)
    x.matricula = x.matricula or _first(r"MATR[ÍI]CULA:\s*([\d.]*\d)", d).replace(".", "")
    x.appraisal = x.appraisal or row.appraisal
    for n, date, low in ((1, row.date_1, row.price_1), (2, row.date_2, row.price_2)):
        if not getattr(x, f"date_{n}")[:10]:
            setattr(x, f"date_{n}", date)
        if not getattr(x, f"price_{n}"):
            setattr(x, f"price_{n}", low)
