"""Copies of the matrícula: where one is inside a notice, when it was issued, and the entries a notice cites.

A copy names owners, spouses and debtors, so none is published again: the page links to the seller's own file, at the
right page. Nothing here returns a name.
"""
import re
from datetime import date

_MONTHS = ("janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
           "novembro", "dezembro")
_DATE = rf"(\d{{1,2}})(?:o|\.o)?\s*(?:[/.,]\s*(\d{{2}})\s*[/.,]\s*|de\s+({'|'.join(_MONTHS)})\s+de\s+)(\d{{4}})"

# ---------------------------------------------------------------- the day it was issued

# The registry's own words for the day of the copy. An entry's own closing line ("dou fé. Rio de Janeiro, 28 de maio
# de 2019") reads much like the certificate's, so those only count beside words an entry does not have.
_ISSUED = [re.compile(p) for p in (
    rf"\bdata da certidao\s*:?\s*{_DATE}",
    rf"\bcertidao (?:emitida|expedida) (?:em|aos|as)\s*:?\s*(?:\d\d:\d\d\s*h?\.?\s*)?(?:em\s+)?{_DATE}",
    rf"\bsolicitado por\s*:.{{0,90}}?\bdata\s*:\s*{_DATE}\s*,?\s*\d{{1,2}}:\d",  # ONR's stamp on a view
    rf"\bvisualizado em\s*:?\s*{_DATE}",
    rf"\bemitida eletronicamente por .{{3,80}}? em {_DATE}\s*,? as \d\d:\d\d",
    rf"\bcertidao expedida as \d\d:\d\d\s*h.{{0,60}}?,\s*{_DATE}",
    rf"\bpresente certidao,? solicitada em {_DATE}",
    rf"\bdo ano de dois mil e [a-z ]{{3,20}}\({_DATE}\) as \d\d:\d\d",
    rf"\bassin[oa] (?:digital|eletronica)mente\.[a-z ,]{{0,40}}{_DATE}\s*,?\s*as \d\d:\d\d",
    rf"\bjaneiro\s*,\s*{_DATE}\s*\.?\s*\d\d:\d\d\s+o oficial",
    rf"\b(?:busca|pesquisa) (?:efetuada|realizada) ate\s*(?:o dia\s*)?{_DATE}",
    rf"\bprenota(?:do|da|coes realizada)s? ate o dia anterior\.?.{{0,60}}?,\s*{_DATE}",
    rf"{_DATE}[.,;\s]*(?:as \d\d:\d\d(?::\d\d)?\s*h?[.,;\s]*)?(?:a )?(?:presente )?certidao (?:foi confeccionada|e assinada|foi assinada)",
)]
_ANY_DATE = re.compile(rf"(?<![\d/.])(?:{_DATE})(?![\d/])")
_EXPIRES = re.compile(r"\b(?:valid[ao]|validade|vencimento|vence|disponivel|prazo)\b[^.]{0,60}$")


def _day(m: re.Match) -> date | None:
    d, month, name, year = m.groups()[-4:]
    try:
        return date(int(year), int(month) if month else _MONTHS.index(name) + 1, int(d))
    except ValueError:
        return None


def issued(folded: str, today: date | None = None) -> str:
    """The day the registry issued this copy, as ISO, or "". `folded` is documents.fold(clean(text))."""
    today = today or date.today()
    found = [d for p in _ISSUED for m in p.finditer(folded) if (d := _day(m)) and d <= today]
    if not found:
        return ""
    best = max(found)
    # Nothing is written on a copy after it was issued. A later day means that what was read is an entry's date.
    for m in _ANY_DATE.finditer(folded):
        d = _day(m)
        if d and best < d <= today and (d - best).days > 5 and not _EXPIRES.search(folded[max(0, m.start() - 80):m.start()]):
            return ""
    return best.isoformat()


# ---------------------------------------------------------------- a copy inside a notice

_ENTRY = re.compile(r"\b(?:r|av)\s*[.\-–]{0,2}\s*\d{1,3}\s*[-–/.]\s*(?:m\s*[-–.]?\s*)?\d{0,3}\.?\d{3}\b")
_SHEET = re.compile(r"\bregistro geral\b|\blivro\s*(?:n[o.]*\s*)?2\b|\bcnm\s*:?\s*\d{6}\b|\bficha\s*(?:n[o.]*\s*)?\d")
_CLOSING = re.compile(r"\bart(?:igo)?\.?\s*19\b.{0,40}\b6\.?015\b|\bpresente certidao\b|\binteiro teor\b.{0,80}\bmatricula\b")
_NOTICE = re.compile(r"\bleilo(?:es|eir[oa])\b|\bleilao\b|\barrematante\b|\barrematacao\b|\blance\b|\bedital de\b")


def is_sheet(page: str) -> bool:
    """Whether a page (folded) is a sheet of a matrícula, and not a notice that talks about one."""
    page = " ".join(page.split())
    if len(_NOTICE.findall(page)) >= 3:
        return False
    signs = bool(_SHEET.search(page)) + bool(_CLOSING.search(page)) + (len(_ENTRY.findall(page)) >= 2)
    return signs >= 2


def attached(pages: list[str]) -> tuple[int, int] | None:
    """(first, last) page, from 1, of the longest run of matrícula sheets after the first page of a notice."""
    runs, start = [], None
    for n, page in enumerate([*pages, ""], 1):
        if n > 1 and is_sheet(page):
            start = start or n
        elif start:
            runs.append((start, n - 1))
            start = None
    return max(runs, key=lambda r: r[1] - r[0]) if runs else None


# ---------------------------------------------------------------- the entries a notice cites

_KINDS = (
    ("alienacao_fiduciaria", r"(?:alienacao|propriedade) fiduciaria"),
    ("hipoteca", r"hipotecas?\b"),
    ("penhora", r"penhoras?\b"),
    ("arresto", r"arrestos?\b"),
    ("sequestro", r"sequestros?\b"),
    ("indisponibilidade", r"indisponibilidades?\b"),
    ("usufruto", r"usufrutos?\b"),
    ("inalienabilidade", r"(?:clausulas? de )?(?:inalienabilidade|impenhorabilidade|incomunicabilidade)\b"),
    ("arrolamento", r"arrolamento\b"),
    ("acao", r"(?:existencia de |distribuicao de |ajuizamento de )?acao\b|execucao\b"),
    ("promessa", r"promessa de (?:compra|venda|cessao)"),
)
_CITED = re.compile(
    r"(?<![\w.])(r|av|registro|averbacao)\s*[.\-–]{0,2}\s*(?:n[o.]*\s*)?0*(\d{1,3})(?![\d.]*\d)(?:\s*[-/]\s*(?:m\s*[-.]?\s*)?\d[\d.]{2,8})?"
    r"[\s.,:;()\-–]*(?:(?:consta|refere-se|referente|relativ[oa]|registro|averbacao|uma?|de|da|do|a|o|e|sobre)\s+){0,3}")
_LIFTED = re.compile(r"\b(?:cancelad|baixad|baixa d|cancelamento|levantad|extint)")
MAX_ENTRIES = 12


def cited(folded: str) -> list[dict]:
    """[{act: "R-5", kind: "hipoteca"}] for the burdens a notice places at an entry. One it says was lifted is left out."""
    out: dict[str, str | None] = {}
    marks = list(_CITED.finditer(folded))
    for i, m in enumerate(marks):
        rest = folded[m.end():m.end() + 45]
        kind = next((name for name, words in _KINDS if re.match(words, rest)), None)
        if not kind:
            continue
        act = f"{'R' if m.group(1).startswith('r') else 'AV'}-{int(m.group(2))}"
        end = min(marks[i + 1].start() if i + 1 < len(marks) else len(folded), m.end() + 220)
        lifted = _LIFTED.search(folded[m.end():end])
        if act in out and out[act] != kind:
            out[act] = None  # two readings of one entry: neither is shown
        elif act not in out:
            out[act] = None if lifted else kind
    return [{"act": act, "kind": kind} for act, kind in out.items() if kind][:MAX_ENTRIES]
