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
# A certificate an entry was based on, from another office.
_OTHER = r"(?![^.;]{0,60}\b(?:prefeitura|municip\w*|inss|receita|fazenda|casamento|obito|nascimento|divorcio|registro civil)\b)"
_ISSUED = [re.compile(p) for p in (
    rf"\bdata da certidao\s*:?\s*{_DATE}{_OTHER}",
    rf"\bcertidao (?:emitida|expedida) (?:em|aos|as)\s*:?\s*(?:\d\d:\d\d\s*h?\.?\s*)?(?:em\s+)?{_DATE}{_OTHER}",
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
OLDEST_DAYS = 5 * 365  # a copy published for a sale that is still open is not older; a date like that is an entry's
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
    if not found or (today - max(found)).days > OLDEST_DAYS:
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
_NOTICE = re.compile(r"\bleilo(?:es|eir[oa])\b|\bleilao\b|\barrematantes?\b|\blances?\b|\bedital d[eo] (?:leilao|praca|hasta)\b")


def is_sheet(page: str) -> bool:
    """Whether a page (folded) is a sheet of a matrícula. One with a single word of a sale's terms is not: taking it for
    a copy would hide those terms."""
    page = " ".join(page.split())
    return not _NOTICE.search(page) and like_sheet(page)


def like_sheet(page: str) -> bool:
    """The same, sale words or not. An entry on such a page may be the copy's own history, not what the notice cites."""
    page = " ".join(page.split())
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
    # From the sheet's header to the registry's closing words.
    runs = [(a, b) for a, b in runs if _SHEET.search(" ".join(pages[a - 1].split()))
            and any(_CLOSING.search(" ".join(p.split())) for p in pages[a - 1:b])]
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
_LIFTED = re.compile(r"\b(?:cancelad|cancelament|baixad|baixas?\b|liberac|levantad|levantament|extint|quitad|desconstitui|revogad|liberad|sem efeito|"
                     r"insubsistent|nao (?:consta|ha|existe|subsiste)|inexist)")
# What the buyer or the court will do after the sale says nothing about today.
_LATER = re.compile(r"\b(?:arrematante|comprador|adquirente|sera|serao|devera|deverao|providenci|por conta|custas|despesas|emolumentos)")
_SENTENCE = re.compile(r"\.\s+(?!\d)")  # "R. 5" is one entry, not the end of a sentence
MAX_ENTRIES = 12


def _act(m: re.Match) -> str:
    return f"{'R' if m.group(1).startswith('r') else 'AV'}-{int(m.group(2))}"


def cited(folded: str) -> list[dict]:
    """[{act: "R-5", kind: "hipoteca"}] for the burdens a notice places at an entry. When any sentence about an entry
    speaks of lifting or absence, the entry is left out: showing a dead burden is worse than missing one."""
    out: dict[str, str | None] = {}
    lifted: set[str] = set()
    before: set[str] = set()
    for sentence in _SENTENCE.split(folded):
        first = _CITED.search(sentence)
        gone = _LIFTED.search(sentence)
        heading = bool(first and gone and gone.start() < first.start())  # "Canceladas: R-5 penhora; R-6 penhora"
        for clause in sentence.split(";"):
            marks = list(_CITED.finditer(clause))
            acts, burdens = {_act(m) for m in marks}, set()
            for m in marks:
                rest = clause[m.end():m.end() + 45]
                kind = next((name for name, words in _KINDS if re.match(words, rest)), None)
                if kind:  # two readings of one entry: neither is shown
                    out[_act(m)] = kind if out.get(_act(m), kind) == kind else None
                if _act(m) in out:
                    burdens.add(_act(m))
            if heading or _LIFTED.search(clause):
                lifted |= acts
                if not burdens and (acts or not _LATER.search(clause)):  # "Cancelamento na AV-7." speaks of the one before
                    lifted |= before
                kinds = {name for name, words in _KINDS if re.search(rf"\b(?:cancelament\w*|baixas?|levantament\w*|liberac\w*) d[aeo]s? {words}", clause)}
                lifted |= {act for act, kind in out.items() if acts and kind in kinds}
            before = burdens or before
    if re.search(r"\bconsolida(?:cao|da|do|r)\b", folded):  # the creditor became the owner: that lien is spent
        lifted |= {act for act, kind in out.items() if kind == "alienacao_fiduciaria"}
    return [{"act": act, "kind": kind} for act, kind in out.items() if kind and act not in lifted][:MAX_ENTRIES]
