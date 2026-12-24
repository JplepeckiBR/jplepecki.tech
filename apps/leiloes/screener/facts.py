"""Bathrooms, floor, year of construction and running costs of a home, from the text of an ad, a notice or a valuation.

Rules, not a model. Every reader takes text folded by documents.fold (lower case, no accents) that is already known
to be about one property, and returns nothing when the text is unclear or contradicts itself: see docs/fields.md.
"""
import datetime
import re

NAMES = ("bathrooms", "floor", "condo_fee", "iptu", "built", "apparent_age")

_UNITS = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6, "sete": 7,
          "oito": 8, "nove": 9}
_TENS = {"dez": 10, "quinze": 15, "vinte": 20, "trinta": 30, "quarenta": 40, "cinquenta": 50, "sessenta": 60,
         "setenta": 70, "oitenta": 80, "noventa": 90}
_COUNT = r"(?<![\d./])(?<!\d,)\b(\d{1,2}|" + "|".join(_UNITS) + r")\b(?:\s*\([^)]{1,12}\))?\s*"
_MONEY = r"r\$\s*(\d{1,3}(?:\.\d{3})+(?:,\d{1,2})?|\d+(?:,\d{1,2})?)(?![\d.]*\d)"
_YEAR = r"((?:18|19|20)\d\d)(?!\d|[.,]\d|\s*m2)"
_DATE = r"\d{1,2}\s?[/.\-]\s?\d{1,2}\s?[/.\-]\s?(\d{4}|\d{2})(?!\d)"


def _only(values):
    found = set(values)
    return found.pop() if len(found) == 1 else None


def _number(word: str) -> int:
    return int(word) if word.isdigit() else _UNITS[word]


def _amount(s: str) -> float:
    return float(s.replace(".", "").replace(",", "."))


# ---- bathrooms ---------------------------------------------------------------

_BATH = r"(?:banheiros?|bwcs?|wcs?)\b"
_NOT_A_BATH = re.compile(rf"\b{_BATH}\s*(?:completos?\s+)?(?:de|da|do|para|p/)\s*(?:empregad|servic|funcionari|visita|diarista)\w*"
                         r"|\bdependencias?\b[^.;,]{0,40}")


_PARTS = re.compile(r"\b(?:pavimentos?|andares|andar\s*:|(?:primeiro|segundo|1o|2o)\s+andar|quitinetes?|casa (?:da|de) (?:frente|fundos)|duas casas"
                    r"|lojas?|play\w*|salao)\b")


def bathrooms(folded: str, suites: int | None = None) -> int | None:
    """How many the text counts, those of the suites included. A bathroom merely listed ("sala, banheiro") is no count."""
    t = _NOT_A_BATH.sub(" ", folded)
    found = [(_number(m[1]), bool(m[2]), t[max(0, m.start() - 12):m.end() + 12])
             for m in re.finditer(_COUNT + rf"{_BATH}(\s+socia(?:l|is)\b)?", t)]
    found += [(int(m[1]), False, "") for m in re.finditer(r"\bbanheiros?\s*:\s*0?(\d)\b(?![.,]\d)", t)]
    # Caixa's shorthand, as auctioneers copy it: "2 quartos, WC, SL, cozinha" beside "2 WCs, 2 SLs" for more than one.
    if not found and re.search(r",\s*wc,\s*(?:sl\b|cozinha)", t):
        return 1
    # Counted floor by floor, or house by house: no figure is the total. The same count twice is one statement.
    if len({n for n, _, _ in found}) != 1 or len({f for f in found if f[2]}) > 1 and _PARTS.search(t):
        return None
    n, social = found[0][0], any(f[1] for f in found)
    en_suite = suites or 0
    if not suites and re.search(r"\bsuites?\b", t) and not re.search(r"\bsem suites?\b", t):
        return None  # a suite nobody counted: its bathroom may or may not be in the figure
    if social:  # the social bathrooms are the ones outside the suites
        n += en_suite
    elif en_suite and n <= en_suite:
        return None
    return n if 0 < n <= 12 else None


# ---- floor -------------------------------------------------------------------

_ORDINALS = {"primeiro": 1, "segundo": 2, "terceiro": 3, "quarto": 4, "quinto": 5, "sexto": 6, "setimo": 7,
             "oitavo": 8, "nono": 9, "decimo": 10}
_LEVEL = r"(\d{1,2}|" + "|".join(_ORDINALS) + r")\s*(?:\(\w+\)\s*)?\.?\s*[oa]?\.?\s*(andar|pavimento)\b(?!\s*-?\s*(?:garage|de garage|tipo garage|da garage))"
_HOME = r"\b(?:apartamento|apto?|unidade|salas?(?=\s+(?:n?o?\.?\s*)?\d)|imovel|cobertura|edificacao)\b"
_OTHER = re.compile(r"\b(?:vagas?|garage\w*|estacionamento|box|loja|vara|forum|cartorio|escritorio|leiloeir\w+|por andar"
                    r"|pavimentos|andares|sendo|imovel web|imovel on|elevador\w*|portaria|salao|predio (?:de|com))\b")


def floor(folded: str) -> str:
    """"3º andar", "4º pavimento" or "térreo", in the source's own word: the 4th pavimento is often the 3rd andar."""
    found = []

    def add(level: str, word: str) -> None:
        if (level, word) == ("quinto", "andar") and re.search(r"\bquinto andar\b[^.;]{0,30}\b(?:zap|olx|viva ?real|imovel ?web)", folded):
            return  # the property portal, where an appraiser looked prices up
        n = _ORDINALS.get(level) or int(level)
        if 0 < n <= 60:
            found.append(f"{n}º {word}")

    for m in re.finditer(r"\b(andar|pavimento)\s*:\s*(?:(\d{1,2})(?!\d|[/.,]\d)\s*o?\b(?:\s*(andar|pavimento)\b)?|(terreo))", folded):
        found.append("térreo") if m[4] else add(m[2], m[3] or m[1])
    for m in re.finditer(rf"{_HOME}(?P<gap>[^.;]{{0,110}}?)\b(?:localizad[oa]|situad[oa]|posicionad[oa])\s+(?:no|do)\s+(?:{_LEVEL}|(?:andar |pavimento )?(terreo)\b)", folded):
        if not _OTHER.search(m["gap"]):
            found.append("térreo") if m[4] else add(m[2], m[3])
    for m in re.finditer(rf"(?:m2|\d)\. situad[oa] no {_LEVEL},? (?:no terreo, )?(?:com|na|em)? ?posicao", folded):
        add(m[1], m[2])
    # "Apartamento 10º andar", "apto 204 tipo B, 2º pavimento", "composto pelo 18º pavimento"
    for m in re.finditer(rf"{_HOME}\s*(?:n?o?\.?\s*\d{{1,5}}\b)?(?P<gap>[^.;:\d]{{0,18}}?)(?:,|-|\s|\bno\b)\s*{_LEVEL}", folded):
        if not _OTHER.search(m["gap"]) and not re.match(r"\s*:", folded[m.end():]):
            add(m[2], m[3])
    for m in re.finditer(rf"\bimovel composto pelo {_LEVEL}", folded):
        add(m[1], m[2])
    for m in re.finditer(rf"\bbloco \w{{1,3}}, no {_LEVEL}", folded):  # "Bloco 13, no segundo andar"
        add(m[1], m[2])
    for m in re.finditer(r"\bapto?\.? \d{2,4} bl\w*\.? \w{1,3} pav\.? (\d{1,2})\b", folded):  # "APTO. 202 BL 03 PAV 02"
        add(m[1], "pavimento")
    storeys = [f for f in found if f.endswith("andar")]
    return _only(storeys or found) or ""


# ---- age ---------------------------------------------------------------------

_BUILT = (
    rf"\b(?:ano|data|datad[oa])\s+d[ea]\s+(?:sua\s+)?construcao\b(?:\s+d[oae]\s+(?:edificio|predio|imovel|casa|unidade))?\s*(?::|-|e|foi)?\s*(?:e\s+|de\s+|em\s+)?(?:o\s+ano\s+de\s+)?{_YEAR}",
    rf"\b(?:construid|edificad)[oa]\s*,?\s*(?:(?:no|em)\s+(?:o\s+)?ano\s+(?:de\s+)?|em\s+|desde\s+)?(?:\d{{1,2}}/\d{{1,2}}/)?{_YEAR}",
    rf"\bconstrucao\s*(?::|,)?\s*(?:e\s+)?(?:concluida\s+)?(?:datada\s+)?(?:de|do|em|no)\s+(?:o\s+)?(?:ano\s+(?:de\s+)?)?{_YEAR}",
    rf"\b(?:construcao|predio|edificio|imovel)\b[^.;:\d]{{0,30}},?\s*datad[oa]\s+(?:de|do ano de)\s+{_YEAR}",
    rf"\bconstrucao\s+data\s+(?:do\s+ano\s+)?de\s+{_YEAR}",
    rf"\bidade\s*(?:construtiva\s+)?(?:d[oa]\s+(?:imovel|predio|construcao)\s*)?(?::|de|correspondente ao ano de)?\s*(?:\d{{1,3}}\s+anos\s*\()?{_YEAR}",
)
# The occupancy permit: granted when a building was finished, so its year stands for the construction's.
_PERMIT = rf"\bhabite-?\s?se\b[\"”']?(?:(?!process|protocol)[^.;]){{0,75}}?\b(?:concedid[oa]\s*(?:em|a|no dia)?|expedid[oa]\s*em|em|de|datad[oa]\s+de)\s*:?\s*\(?{_DATE}"
# "certidão de habite-se nº 161/18": the permit's number carries its year.
_PERMIT_NUMBER = r"\bhabite-?\s?se\b[\"”']*\s*(?:1a via\s*)?(?:de\s+)?n\.?\s?[o.]?\.?\s*\d{1,6}/((?:19|20)\d\d|\d\d)(?![\d/])"
# What an appraiser compared the property with, or what was done to it later.
_NOT_THIS = re.compile(r"\b(?:amostras?|comparativ\w+|similar\w*|paradigma|reform\w+|modernizad\w+|ampliad\w+|vizinh\w+"
                       r"|muro)\b[^.;,]{0,40}$|\b(?:piscina|garage\w*)\s*$"
                       r"|\bque teve (?:o )?seu\s*$")  # "foi construído o nº 81 da outra rua, que teve o seu habite-se"


def _century(year: str, now: int) -> int:
    n = int(year)
    return n if n > 99 else n + (2000 if n + 2000 <= now else 1900)


def built(folded: str) -> int | None:
    now = datetime.date.today().year

    def years(pattern: str) -> list[int]:
        return [y for m in re.finditer(pattern, folded)
                if 1850 <= (y := _century(m[1], now)) <= now
                and not _NOT_THIS.search(folded[max(0, m.start() - 60):m.start()])]

    said = [y for p in _BUILT for y in years(p)]
    return _only(said) if said else (_only(years(_PERMIT)) if years(_PERMIT) else _only(years(_PERMIT_NUMBER)))


_WORDS = "|".join((*_TENS, *_UNITS))
_AGE = re.compile(rf"\bidade\s+(?:aparente|estimada|aproximada)(?:\s+(?:do|da)\s+(?:imovel|predio|construcao|edificacao))?"
                  rf"\s*(?::|e|em|estimada)?\s*(?:de\s+)?(?:aproximadamente\s+|cerca\s+de\s+)?(?:(\d{{1,3}})|({_WORDS})(?:\s+e\s+({_WORDS}))?)\b"
                  r"(?:\s*\([^)]{1,30}\))?\s*anos\b(?!\s+(?:de\s+vida|remanesc))")


def apparent_age(folded: str) -> int | None:
    """The age a valuation gives the building by its looks."""
    values = []
    for m in _AGE.finditer(folded):
        words = _TENS | _UNITS
        values.append(int(m[1]) if m[1] else words[m[2]] + (words[m[3]] if m[3] else 0))
    age = _only(values)
    return age if age and age <= 150 else None


# ---- running costs -------------------------------------------------------------

_OWED = re.compile(r"debito|divida|atras|em aberto|vencid|execuc|inadimpl|parcelas?\b|acordo|total|atualizad|penhor|cobranca")
_MONTH = r"(?:mes|mensal|mensais|mensalmente)"


def _charges(folded: str, patterns: tuple[str, ...], low: float, high: float) -> float | None:
    values = []
    for p in patterns:
        for m in re.finditer(p, folded):
            around = folded[max(0, m.start() - 50):m.end() + 25]
            if not _OWED.search(re.split(r"[;•]", around[:50 + m.end() - m.start()])[-1]):
                values.append(_amount(m["v"]))
    value = _only(values)
    return value if value and low <= value <= high else None


_V = _MONEY.replace("(", "(?P<v>", 1)
_FEE = r"\b(?:taxa|cota|valor|despesa)?\s*(?:d[eoa]\s+)?(?:condominio|condominial|condominiais)\b"
_CONDO = (
    rf"{_FEE}\s*\(?\s*(?:/|por|ao|no)?\s*{_MONTH}\s*\)?\s*(?:e|:|de|no valor de|aproximad\w+(?: de)?|-)?\s*(?:de\s+)?{_V}",
    rf"{_FEE}\s*(?::|e de|de|no valor de|-)?\s*(?:aproximadamente\s+|cerca de\s+)?{_V}\s*(?:\([^)]{{1,80}}\)\s*)?(?:/|por|ao|,)?\s*{_MONTH}\b",
)
_TAX = (
    rf"\biptu\s*\(?\s*(?:/|por|ao)?\s*(?:ano|anual)\s*\)?\s*(?:e|:|de|no valor de|-)?\s*(?:aproximad\w+\s+)?(?:de\s+)?{_V}",
    rf"\biptu\s*(?::|de|-)?\s*{_V}\s*(?:/|por|ao)?\s*(?:ano|anual|anuais)\b",
    rf"\biptu\s+20\d\d\s*:\s*{_V}\s*(?=\((?:em pagamento|em dia|isento|quitado|pago))",  # D1Lance's running costs
)


def condo_fee(folded: str) -> float | None:
    """Reais a month. Never arrears."""
    return _charges(folded, _CONDO, 30, 40_000)


def iptu(folded: str) -> float | None:
    """The property tax, reais a year. Never arrears, nor a figure whose period is not stated, nor one waived."""
    if re.search(r"\biptu\b(?:[^.;]|\.(?=\d)){0,40}\(?\bisent[oa]\b", folded):
        return None
    return _charges(folded, _TAX, 20, 500_000)


def read(folded: str, kind: str, suites: int | None = None) -> dict:
    """Every fact the text states, for a property of this kind."""
    home = kind in ("apartamento", "casa", "")
    out = {
        "bathrooms": bathrooms(folded, suites) if home else None,
        "floor": floor(folded) if kind in ("apartamento", "comercial") else "",
        "condo_fee": condo_fee(folded),
        "iptu": iptu(folded),
        "built": built(folded) if kind not in ("terreno", "rural") else None,
        "apparent_age": apparent_age(folded) if kind not in ("terreno", "rural") else None,
    }
    return {k: v for k, v in out.items() if v}
