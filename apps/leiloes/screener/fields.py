"""Extract listing fields from Portuguese ad text with rules and regex.

`fill` only writes fields that are still empty, and leaves a field empty when the text is unclear.
"""
import re

from . import facts, legal
from .documents import NOT_CLEARED, fold
from . import geo
from .models import Listing
from .text import norm as text_norm

_NUMBER_WORDS = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "três": 3, "quatro": 4, "cinco": 5,
                 "seis": 6, "sete": 7, "oito": 8}
_COUNT = r"(?<![\d/])(?<!\d[.,])\b(\d{1,2}|" + "|".join(_NUMBER_WORDS) + r")\b(?:\s*\([^)]{1,20}\))?\s*"


def number(s: str) -> float:
    """'1.200' -> 1200, '54,6837' -> 54.6837, '45.754,00' -> 45754, '62.5' -> 62.5."""
    if "," in s:
        return float(s.replace(".", "").replace(",", "."))
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        return float(s.replace(".", ""))
    head, dot, tail = s.rpartition(".")  # "4.501.52": a typo where the last dot is the decimal one
    return float(head.replace(".", "") + dot + tail)


def _count(s: str) -> int:
    return _NUMBER_WORDS.get(s.lower()) or int(s)


# ---- areas -----------------------------------------------------------------

_AREA = re.compile(r"(?<![\d.,])(\d[\d.]*(?:,\d+)?)\s*(m²|m2\b|mts²|mts2\b|metros\s+quadrados|hectares?\b)", re.I)
# Where one statement ends: a full stop that is not an abbreviation or thousands separator, ";" or "|".
_BREAK = re.compile(r"(?<![\s.][A-Za-z])(?<!\bmatr)(?<!\bapto)\.(?=\s+[A-ZÀ-Ü0-9])|[;|•]")
_NOT_AN_AREA = re.compile(r"comum|piscina|equivalente|fra[çc][ãa]o|por\s+m|valor\s+d[oe]\s+m|pre[çc]o|"
                          r"descoberta|varanda|terra[çc]o|quintal|[aá]rea\s+livre|m[ée]dia|amostra|homogeneiz", re.I)
# Ground that carries a right of way, the part someone leases, what may be built, an exclusive yard: not the
# property's size.
_NOT_THE_PROPERTY = re.compile(r"servid[ãa]o|[aá]rea\s+(?:a\s+ser\s+)?(?:locada|arrendada)|em\s+uso\s+pelo|permitid[ao]|"
                               r"ocupa[çc][ãa]o\s+m[áa]xima|potencial\s+construtivo|(?:uso|utiliza[çc][ãa]o)\s+exclusiv[oa]", re.I)
# A figure that closes a plot's measurements is the plot's.
_MEASURES = re.compile(r"\blado\s+(?:direito|esquerdo)\b|\bde\s+frente\b|\bde\s+fundos?\b|\bconfronta", re.I)
_LABELS = (
    ("private", re.compile(r"privativ[ao](?:\s+(?:edificad|constru[ií]d)[ao]\s*)?|[aá]rea\s+[uú]til|metragem\s+[uú]til|"
                           r"(?:edificad|constru[ií]d)[ao]\s+de\s+propriedade\s+exclusiva", re.I)),
    ("land", re.compile(r"terreno|[aá]rea\s+d[oe]\s+lote|lote\s+(?:[uú]nico\s+)?(?:de|com)\b", re.I)),
    ("total", re.compile(r"constru[ií]d[ao]|edificad[ao]|[aá]rea\s+total|total\s+de|constru[çc][ãa]o", re.I)),
)


def _label(before: str, after: str) -> str:
    """Which area the number is: private, total, land, plain (not labelled) or "" (not the property's)."""
    if re.match(r"\s*\(\s*privativa\s*\+\s*comum", after, re.I):
        return "total"
    head = before[-60:]
    # "área de utilização exclusiva de 681 m², medindo ... de frente" is the lot itself in a condominium of plots.
    if re.search(r"(?:uso|utiliza[çc][ãa]o)\s+exclusiv[oa]\b[^.;]{0,25}$", head, re.I) and re.match(r"\s*,?\s*medindo", after, re.I):
        return "land"
    # "... de uso exclusivo, com área edificada de propriedade exclusiva de": the last words name the property's own.
    if _NOT_THE_PROPERTY.search(before[-70:]) and not re.search(r"de\s+propriedade\s+exclusiva(?:\s+de)?\s*$", head, re.I):
        return ""
    if re.search(r"n[º°]\s*\d+\s+que\b[^.;]{0,60}$", head):
        return ""  # "o nº 20 que ... tem 61 m²" is one of several plots
    if re.search(r"R\$\s*[\d.,]+\s*/?\s*$", head) or after.startswith("/"):
        return ""
    # "81,09m² de área privativa": the label may follow the number.
    tail = re.match(r"\s*(?:\([^)]{0,80}\)\s*)?(?:de\s+)?(?:[aá]rea\s+)?(privativ[ao]s?|[uú]til|constru[ií]d[ao]s?|"
                    r"edificada|de\s+terreno|total|comum)\b(?!\s*(?:d[eo]\s+\w+\s*)?:\s*\d)", after, re.I)
    if tail:
        word = tail.group(1).lower()
        if word == "comum":
            return ""
        if word.startswith(("privativ", "útil", "util")):
            return "private"
        return "land" if "terreno" in word else "total"
    if re.search(r"terreno\s+com\s+(?:uma\s+)?[aá]rea(?:\s+total)?(?:\s+de)?\s*(?:aproximadamente\s*)?$", head, re.I):
        return "land"
    # The label closest to the number wins.
    hits = [(m.end(), name) for name, p in _LABELS for m in p.finditer(head)]
    best = max(hits, default=None)
    near = head[-35:]
    spoiler = max((m.end() + len(head) - len(near) for m in _NOT_AN_AREA.finditer(near)), default=None)
    if spoiler is not None and (best is None or spoiler > best[0]):
        return ""
    if best is None and re.search(r"com\s+(?:a\s+)?[aá]rea(?:\s+de)?\s*$", head, re.I) and _MEASURES.search(before):
        return "land"
    if best and best[1] == "land" and re.search(r"fra[çc][ãa]o", head, re.I):
        return ""  # "fração de 1/680 do terreno, com 45 m²" is ambiguous
    return best[1] if best else "plain"


def areas(text: str) -> dict[str, list[float]]:
    found: dict[str, list[float]] = {}
    end = 0
    for m in _AREA.finditer(text):
        clause = _BREAK.split(text[max(end, m.start() - 90):m.start()])[-1]
        end = m.end()
        value = number(m.group(1).rstrip("."))
        hectare = m.group(2).lower().startswith("hectare")
        label = "land" if hectare else _label(clause, text[m.end():m.end() + 100])
        value = value * 10_000 if hectare else value
        if label and 8 <= value <= 5e8:
            found.setdefault(label, []).append(round(value, 2))
    return found


def _distinct(values: list[float]) -> int:
    kept: list[float] = []
    for v in values:
        if all(abs(v - k) > 0.05 * k for k in kept):
            kept.append(v)
    return len(kept)


def _says_built(text: str, value: float) -> bool:
    return any(abs(number(m.group(1).rstrip(".")) - value) < 0.01 for m in re.finditer(
        r"(?:[aá]rea\s+(?:constru[ií]da|edificada)|constru[çc][ãa]o)\s+(?:de\s+|com\s+)?(\d[\d.]*(?:,\d+)?)", text, re.I))


def _fill_areas(x: Listing, texts: list[str]) -> None:
    for t in texts:
        found = areas(t)
        if x.kind == "apartamento":  # bigger figures belong to the whole building's land
            found = {k: [v for v in values if v <= 2000 or k == "land"] for k, values in found.items()}
        # Three different figures under one label usually means a notice with several properties.
        for label, attr in (("private", "area_private"), ("total", "area_total"), ("land", "area_land")):
            values = found.get(label, [])
            if getattr(x, attr) is None and values and _distinct(values) < 3:
                setattr(x, attr, values[0])
        plain = found.get("plain", [])
        if plain and _distinct(plain) == 1:
            attr = "area_land" if x.kind in ("terreno", "rural") else "area_total"
            if x.area_private is None and x.area_total is None and getattr(x, attr) is None:
                setattr(x, attr, plain[0])
    # One figure for both is the ground, unless the ad says that much is built.
    if x.kind not in ("terreno", "rural") and x.area_total and x.area_total == x.area_land and not any(_says_built(t, x.area_total) for t in texts):
        # A bare figure in the title may have been taken before the line that says how much is built.
        x.area_total = next((v for t in texts for v in areas(t).get("total", []) if v != x.area_land), None)


# ---- rooms -----------------------------------------------------------------

_BEDROOM = r"(?:quartos?|qtos?\.?|qts?\b\.?|dormit[óo]rios?|dorms?\.?)(?!\w)(?!\s+de\s+(?:empregad|servi[çc]))"
_SUITE = r"(?:(?:luxuosas?|amplas?|[óo]timas?|belas?)\s+)?su[íi]tes?\b"
_ONE_OF_THEM = re.compile(r"\bum(?:a)?\s+del[ea]s\s+(?:(?:é|sendo|com)\s+)?(?:uma\s+)?su[íi]te\b", re.I)


def rooms(text: str) -> tuple[int | None, int | None]:
    """(bedrooms, suites)."""
    suite = re.search(_COUNT + _SUITE, text, re.I)
    suites = _count(suite.group(1)) if suite else 1 if _ONE_OF_THEM.search(text) else None
    bed = re.search(_COUNT + _BEDROOM, text, re.I)
    bedrooms = _count(bed.group(1)) if bed else None
    if not bed and (m := re.search(r"\bquartos\s*:\s*(\d)\b", text, re.I)):
        bedrooms = int(m.group(1))
    # "uma suíte, dois quartos" adds up; "3 quartos, sendo 1 suíte" does not.
    if bed and suite and suite.end() <= bed.start() and re.fullmatch(r"\s*(,|e|\+|mais)\s*", text[suite.end():bed.start()]):
        bedrooms += suites
    if bedrooms is None and re.search(r"\b(quarto e sala|sala e quarto)\b", text, re.I):
        bedrooms = 1
    if suites and bedrooms and suites > bedrooms:
        suites = None
    return bedrooms or None, suites or None


def parking(text: str) -> int | None:
    for m in re.finditer(_COUNT + r"vagas?\b", text, re.I):
        # "das 84 vagas que o empreendimento possui" counts the whole building's.
        if not re.match(r"(?:\s+de\s+garagem)?\s+que\s+o\s+(?:empreendimento|edif|condom|pr[ée]dio)", text[m.end():], re.I):
            return _count(m.group(1)) or None
    if re.search(r"(?<!n[ãa]o tem )(?<!sem )\b(?:com|possui|direito (?:ao uso de |[aà] ))\s*(?:uma\s+)?vaga\b", text, re.I):
        return 1
    if (m := re.search(r"\bvagas(?:\s+de\s+garagem)?\s*:\s*(\d{1,2})\b", text, re.I)) and int(m[1]) <= 10:
        return int(m[1]) or None  # more is the building's count
    # "sala, 2 quartos + vaga", "apartamento e vaga de garagem"
    for m in re.finditer(r"(?:\+|\be)\s*(?:uma\s+)?vaga\b(?!\s+(?:de|para)\s+(?:visit|defic|idos|mor))", text, re.I):
        if not re.search(r"\b(?:sem|nem|n[ãa]o)\b[^.;]*$", text[max(0, m.start() - 80):m.start()], re.I):
            return 1
    return None


# ---- what is being sold ----------------------------------------------------

_SHARE = re.compile(
    r"(?<![\d.,])(\d{1,2}(?:[.,]\d+)?)\s*%\s*(?:\([^)]{1,40}\)\s*)?(?:d[oae]s?\s+)"
    r"(?:direitos?(?:\s+e\s+a[çc][ãa]o)?\s+(?:sobre|ao|à|do|da)\s+(?:o\s+|a\s+)?)?(?:im[óo]vel|apartamento|casa\b|"
    r"propriedade|bem\b|lote\b|terreno\s+(?:situad|localizad)|direitos\s+(?:aquisitivos|e\s+a[çc])|nua[- ]propriedade)", re.I)
_FRACTION = re.compile(
    r"(?<![\d./,])\b(?P<f>1/[2-9]|2/3|3/4|um\s+ter[çc]o|dois\s+ter[çc]os|um\s+meio)(?![\d/])\s*(?:\([^)]{1,30}\)\s*)?"
    r"(?:d[oae]s?\s+|sobre\s+(?:o\s+|a\s+)?)(?P<of>direitos|im[óo]vel|apartamento|casa\b|loja\b|sala\b|propriedade|"
    r"bem\b|pr[ée]dio|lote\b|terreno\s+(?:situad|localizad)|nua[- ]propriedade)", re.I)
_FRACTION_WORDS = {"um terco": 33.33, "dois tercos": 66.67, "um meio": 50.0}
_HALF = re.compile(r"(?:\bmetade|\b1/2)\s+(?:\([^)]{1,20}\)\s*)?d[oa]\s+(?:im[óo]vel|apartamento|casa\b|lote\b|terreno\b)", re.I)


def _shares(text: str):
    """(position, percent) of every part of a property the text mentions."""
    for m in _SHARE.finditer(text):
        value = number(m.group(1))
        if 0 < value < 100:
            yield m.start(), value
    for m in _FRACTION.finditer(text):
        # "fração de 1/4 do lote" is a flat's part of the ground, not a part of the property.
        if m.group("of").lower().startswith(("lote", "terreno")) and re.search(r"fra[çc][ãa]o[^.;]{0,20}$", text[:m.start()], re.I):
            continue
        f = " ".join(m.group("f").lower().replace("ç", "c").split())
        if "/" in f:
            top, bottom = f.split("/")
            yield m.start(), round(100 * int(top) / int(bottom), 2)
        else:
            yield m.start(), _FRACTION_WORDS[f]
    for m in _HALF.finditer(text):
        yield m.start(), 50.0


def share(text: str) -> float | None:
    """The part a title or headline names."""
    return next((value for _, value in _shares(text)), None)


# Wording that says the part named next is what is being sold, and wording of the property's history.
_ON_SALE = re.compile(
    r"(?:\bleil[ãa]o\s+(?:(?:d[eao]s?|sobre)\s+)?|\b(?:venda|aliena[çc][ãa]o)\s+(?:judicial\s+)?(?:d[eao]s?\s+)?|"
    r"\b(?:ser[áa]|vai\s+ser)\s+(?:levad|vendid|leiload|alienad|apregoad|ofertad)\w*[^.;]{0,60}|"
    r"\b(?:objeto|bem|lote(?:\s+\d+)?)\s*:\s*[^.;]{0,30}|"
    r"\bdireitos?(?:\s+e\s+a[çc](?:[ãa]o|[õo]es))?\s+(?:(?:correspondentes?|relativos?|referentes?)\s+)?"
    r"(?:a|à|ao|sobre|de)\s+(?:a\s+)?)[(“\"']?$", re.I)
_HISTORY = re.compile(r"\bR[-.\s]?\d+\b|\bAV[-.\s]?\d+|registrad|averb|\bconsta\b|cess[ãa]o|doa[çc][ãa]o|partilha|"
                      r"heran[çc]a|transmi|adquiri|compra\s+e\s+venda|penhora\s+(?:d[aeo]|sobre)|arrolamento|usufruto|"
                      r"hipoteca|formal\s+de", re.I)


# "Valor da fração ideal de 1/8 (12,5%) objeto do leilão"
_SHARE_SOLD = re.compile(r"(?:fra[çc][ãa]o|parte)\s+ideal\s+de\s+(?:(1)/(\d{1,2})|(\d{1,2}(?:,\d+)?)\s*%)\s*(?:\([^)]{1,30}\))?\s*,?\s*"
                         r"(?=objeto\s+d[oa]\s+(?:leil[ãa]o|venda|aliena|hasta|praceamento))", re.I)


def share_on_sale(text: str) -> float | None:
    """The part on sale in running text; a wrong one is worse than none."""
    if m := re.search(legal.SHARE_OF_SEIZED, text_norm(text)):
        return round(100 / int(m.group(1) or 2), 2)
    if m := _SHARE_SOLD.search(text):
        value = 100 / int(m.group(2)) if m.group(2) else number(m.group(3))
        if 0 < value < 100:
            return round(value, 2)
    for at, value in _shares(text):
        before = _BREAK.split(text[max(0, at - 150):at])[-1]
        if not _HISTORY.search(before) and (at < 20 or _ON_SALE.search(before)):
            return value
    return None


_FLAGS = (
    ("direitos", r"direitos?\s+e\s+a[çc](?:[ãa]o|[õo]es)\b|direitos?\s+aquisitivos|\bnua[- ]propriedade|"
                 r"\bdireitos\s+(?:sobre|ao\s+im[óo]vel|do\s+im[óo]vel|heredit[áa]rios|possess[óo]rios)|"
                 r"\bdireitos\s+d[oa]s?\s+(?:devedora?\s+fiduci|fiduciante|promitente\s+comprador|compromiss[áa]ri)"),
    ("direitos", r"\bdireitos\s+que\s+(?:[oa]s?\s+)?(?:executad|devedor)\w*(?:\([ao]?s\))?\s+(?:possu|det[eé]m|t[eê]m)\w*\s+sobre\b"),
    ("uso_e_posse", r"\buso\s+e\s+(?:da\s+)?posse\b|\bdireitos?\s+(?:de|à)\s+posse\b|\bapenas\s+a\s+posse\b"),
    ("acao_judicial", r"ci[êe]ncia\s+d[ae]\s+a[çc][ãa]o\s+judicial|a[çc][ãa]o\s+anulat[óo]ria|"
                      r"exist[êe]ncia\s+de\s+a[çc][ãa]o\s+judicial"),
    ("acao_judicial", r"\bconsta\s+(?:a\s+)?a[çc][ãa]o\s+n[º°o.]"),
    ("area_divergente", r"diverg[êe]ncia\s+(?:de|na|em|entre\s+as)\s+[áa]reas?|[áa]rea\s+divergente"),
)


def flags(text: str) -> list[str]:
    plain = text_norm(text)
    found = [name for name, p in _FLAGS if re.search(p, text, re.I)] + legal.warnings(plain)
    if "recurso_pendente" in found and "acao_judicial" in found and legal.one_matter(plain):
        found = [f for f in found if f != "acao_judicial"]  # one lawsuit is one warning
    return list(dict.fromkeys(found))


# ---- money matters ---------------------------------------------------------

def commission(text: str) -> float | None:
    pct = r"(\d{1,2}(?:,\d+)?)\s*%"
    for p in (pct + r"\s*(?:\([^)]{1,30}\)\s*)?(?:de|a\s+t[íi]tulo\s+de)\s+comiss[ãa]o",
              r"comiss[ãa]o(?:(?!custas)[^;%]){0,90}?" + pct,
              pct + r"[^.;%]{0,20}?comiss[ãa]o\s+(?:d[oa]|ao|à)\s+leiloeir"):
        for m in re.finditer(p, text, re.I):
            value = number(m.group(1))
            if 0 < value <= 10 and re.search(r"leiloeir|arremat", text[max(0, m.start() - 120):m.end() + 120], re.I):
                return value
    return None


def _sentences(text: str) -> list[str]:
    return [s for s in _BREAK.split(text) if s]


_BUYER = (r"(?:por\s+conta|responsabilidade|a\s+cargo)\s+(?:(?:[úu]nica\s+e\s+)?exclusiva\s+)?d[oe]\s+"
          r"(?:arrematante|comprador|adquirente)|(?:arrematante|comprador|adquirente)\s+(?:arcar[áa]|"
          r"dever[áa]\s+(?:arcar|pagar|quitar)|(?:ser[áa]\s+)?respons[áa]ve)|"
          r"quitad[oa]s\s+(?:\w+\s+)?pel[oa]\s+(?:arrematante|comprador|adquirente)")
_NOT_BUYER = (r"sub-?rog|livres?\s+(?:e\s+desembara[çc]ad[oa]s?\s+)?d[eo]s?\s+(?:quaisquer\s+)?(?:d[ée]bitos|d[íi]vidas)|"
              r"(?:por\s+conta|responsabilidade)\s+d[oe]\s+(?:vendedor|comitente)|"
              r"quitad[oa]s\s+(?:[^.;]{0,50}?\s)?pel[oa]\s+(?:vendedor|comitente|banco\b(?!\s+arrematante))")
# Statements that clear every earlier debt at once, without naming IPTU or the condominium.
_ALL_CLEARED = re.compile(
    r"isen[çc][ãa]o\s+d[oe]\s+arrematante\s+em\s+rela[çc][ãa]o\s+(?:[àa]s?\s+)?d[ée]bitos\s+anteriores|"
    r"d[ée]bitos\b[^.]{0,200}?\bsub-?rogar[ãa]o\s+no\s+(?:pre[çc]o|valor|produto)|"
    r"livre\s+(?:e\s+)?desembara[çc]ad[oa]\s+de\s+(?:todos\s+e\s+)?quaisquer\s+d[ée]bitos", re.I)
_TOPIC = {"iptu": r"\bIPTU\b|d[ée]bitos?\s+(?:fiscais|tribut)",
          "condo": r"d[ée]bitos?\s+(?:de\s+)?condom|condominia(?:is|l)\b|d[íi]vidas?\s+(?:de\s+)?condom|cotas\s+condom|"
                   r"\bIPTU\b[^.;]{0,30}\be\s+(?:d[eo]\s+|o\s+)?condom[íi]nio\b"}


def debts(text: str) -> dict:
    """Who pays IPTU and condominium arrears, and how much they are, when the text says."""
    out: dict = {}
    who: dict[str, set] = {"iptu": set(), "condo": set()}
    text = re.sub(r"IPTU\s+anual\s*:?\s*R\$\s*[\d.]+(?:,\d\d)?", " ", text, flags=re.I)  # the yearly tax, not a debt
    for s in _sentences(text):
        topics = [k for k, p in _TOPIC.items() if re.search(p, s, re.I)]
        if not topics:
            continue
        # "Salvo os débitos de condomínio, todos serão sub-rogados": what opens the sentence is left out of the rest.
        if m := re.match(r"\s*(?:salvo|exceto|com\s+exce[çc][ãa]o)\b([^,]*),(.*)", s, re.I | re.S):
            topics = [k for k in topics if not re.search(_TOPIC[k], m[1], re.I)]
            s = m[2]
            if not topics:
                continue
        # "the buyer pays the charges, except IPTU, which comes out of the price"
        exception = re.split(r"\bexceto\b|\bsalvo\b|com\s+exce[çc][ãa]o", s, maxsplit=1, flags=re.I)
        if len(exception) > 1 and re.search(_NOT_BUYER, exception[1], re.I):
            for k in topics:
                who[k].add("vendedor")
        elif NOT_CLEARED.search(text_norm(s)):
            for k in topics:
                who[k].add("comprador")
        # "the buyer will not pay" is no burden on the buyer.
        elif re.search(r"\b(?:arrematante|comprador|adquirente)\s+n[ãa]o\s+(?:\w+\s+){0,2}?(?:arcar|respond|pagar|"
                       r"ser[áa]\s+respons|[ée]\s+respons)", s, re.I):
            continue
        # "the seller pays up to the auction, the buyer from then on": what is owed today is the seller's.
        elif re.search(r"(?:(?:por\s+conta|responsabilidade)\s+d[oe]|quitad[oa]s\s+pel[oa])\s+(?:vendedor|comitente)"
                       r"(?:\s+vendedor[a]?)?\s+at[ée]\s+[ao]\s+(?:data|dia|encerramento|leil|arremata|posse|assinatura)",
                       s, re.I):
            for k in topics:
                who[k].add("vendedor")
        # "from the auction date on, the buyer pays" says nothing about arrears.
        elif re.search(_BUYER, s, re.I) and not re.search(r"a\s+partir\s+d[aeo]|posterior", s, re.I):
            for k in topics:
                who[k].add("comprador")
        elif re.search(_NOT_BUYER, s, re.I):
            for k in topics:
                # what an exception names is not cleared by the rest of the sentence
                if not (len(exception) > 1 and re.search(_TOPIC[k], exception[1], re.I)):
                    who[k].add("vendedor")
        elif len(topics) == 1 and not re.search(r"n[ãa]o\s+h[áa]", s, re.I):
            if m := re.search(r"(?:total\s+de|valor\s+de|:)\s*R\$\s*([\d.]+,\d{2})", s, re.I):
                if re.search(r"d[ée]bito|d[íi]vida", s, re.I):
                    out.setdefault(f"debt_{topics[0]}_amount", number(m.group(1)))
    cleared = any(_ALL_CLEARED.search(s) and not re.search(r"\bexceto\b|\bsalvo\b|com\s+exce[çc][ãa]o", s, re.I)
                  for s in re.split(r"(?<=\.)\s+(?=[A-ZÀ-Ü])", text) if not NOT_CLEARED.search(text_norm(s)))
    for k, values in who.items():
        if values:
            out[f"debt_{k}"] = "parcial" if len(values) > 1 else values.pop()
        elif cleared:  # what a clause says about one of them outranks the general statement
            out[f"debt_{k}"] = "vendedor"
    return out


def _stated(text: str, subject: str, yes: str) -> bool | None:
    no = (rf"n[ãa]o\s+(?:\w+\s+){{0,3}}?(?:{subject})|(?:{subject})\s*:\s*n[ãa]o\b|\bsem\s+(?:possibilidade\s+de\s+)?"
          rf"(?:utiliza[çc][ãa]o\s+de\s+)?(?:{subject})\b(?!\s*,\s*com)")
    if re.search(no, text, re.I):
        return False
    yes += rf"|(?:aceita|permite|admite|pode\s+(?:ser\s+)?(?:utilizar|usar)o?)\s+(?:\w+\s+){{0,3}}?(?:{subject})|(?:{subject})\s*:\s*sim\b"
    return True if re.search(yes, text, re.I) else None


def financing(text: str) -> bool | None:
    return _stated(text, r"financiamentos?(?!\s+ao\s+terrorismo)", r"\bfinanci[áa]vel\b")


def fgts(text: str) -> bool | None:
    return _stated(text, "FGTS", r"possibilidade\s+de\s+(?:uso|utiliza[çc][ãa]o)\s+d[oe]\s+FGTS")


# ---- registry and court ----------------------------------------------------

def matricula(text: str) -> str:
    for m in re.finditer(r"\bmatr(?:[íi]cula(?:d[oa]|s)?|\.)\s*(?:imobili[áa]ria\s*)?(?:do\s+im[óo]vel\s*:\s*)?(?:(?:de|sob)\s+)?(?:o\s+)?(?::\s*)?(?:n\.?[º°o]?\.?[\s:]*)?"
                         r"(\d[\d.]{1,8}\d(?:(?-i:-?[A-Z])(?![\w-]))?)(?![\d/]|-\d\d)", text, re.I):
        if not re.search(r"leiloeir|jucer|juces|servidor|oficial\s+de\s+justi|avaliador|serventia|escriv",
                         text[max(0, m.start() - 70):m.start()], re.I):
            # "47069-A" is another registration than "47069", written with the hyphen or not
            number_ = re.sub(r"(\d)([A-Z])$", r"\1-\2", m.group(1).replace(".", ""))
            if len(number_.split("-")[0]) <= 7:
                return number_
    return ""


_REGISTRY = re.compile(
    r"(?<![\d.,])\b\d{1,2}\s*[º°ªo]?\s*(?:(?:[Oo]f[íi]cio|OF[ÍI]CIO|Servi[çc]o|SERVI[ÇC]O|Zona|Circunscri[çc][ãa]o|[Cc]art[óo]rio|CART[ÓO]RIO)?\s*"
    r"(?:d[oe]\s+|D[OE]\s+)?)(?:RGI\b|CRI\b|RI\b|SRI\b|ORI\b|(?i:registr(?:o|al)\s+(?:geral\s+)?(?:de\s+)?im[óo]veis|registro\s+imobili[áa]rio))"
    r"(?:\s*(?:/|-|d[aeo]\s+(?:Comarca\s+de\s+)?)\s*(?!RJ\b)(?:[A-ZÀ-Ü][\wÀ-ü]+)(?:\s+(?:de\s+|da\s+|do\s+)?[A-ZÀ-Ü][\wÀ-ü]+){0,2})?"
    r"(?:\s*[/-]\s*RJ\b)?")


# Outside the capital the registry is often a numbered "Ofício de Justiça" or a "Circunscrição". Those words also
# name notaries and court offices, so they count only right beside the property's matrícula.
_CITY = r"(?!(?i:sob|n[º°.])\b)[A-ZÀ-Ü][\wÀ-ü]+(?:\s+(?:(?i:de|da|do|das|dos)\s+)?(?!(?i:sob)\b)[A-ZÀ-Ü][\wÀ-ü]+){0,3}"
_OFFICE = (rf"(?<![\d.,])\b\d{{1,2}}\s*[º°ªo]\.?\s*(?i:of[íi]cio(?:\s+de\s+justi[çc]a)?|circunscri[çc][ãa]o)"
           rf"(?:\s*\((?i:registro\s+de\s+im[óo]veis)\))?"
           rf"(?:\s+(?i:da\s+comarca\s+)?(?i:d[aeo])\s+{_CITY})?(?:\s*[/-]\s*RJ\b)?")
_NUMBER = r"(?:(?i:n)\.?\s?[º°o]?\.?\s*)?\d[\d.]*\d(?:-[A-Z])?"
# "... do Serviço Notarial e de Registro de Imóveis do 3º Ofício"
_SERVICE = r"(?:(?i:servi[çc]o\s+(?:notarial|registral)(?:\s+e(?:\s+de)?\s+(?:registral|registro(?:\s+de\s+im[óo]veis)?|notarial))?)\s+(?i:do)\s+)?"
_BESIDE_MATRICULA = (
    re.compile(rf"(?i:matr[íi]cula(?:d[oa])?)\s+(?:(?i:sob)\s+)?(?:(?i:o)\s+)?{_NUMBER}\s*,?\s*(?:(?i:expedida\s+pelo|junto\s+ao|d[oa]|no))\s+"
               rf"(?:(?i:cart[óo]rio)\s+(?:(?i:d[oe])\s+)?)?{_SERVICE}({_OFFICE})"),
    re.compile(rf"(?i:matriculad[oa])\s+(?:(?i:junto)\s+)?(?i:ao|no)\s+(?:(?i:cart[óo]rio)\s+(?:(?i:d[oe])\s+)?)?{_SERVICE}({_OFFICE})\s*,?\s+(?i:sob)\b"),
)
_CIRCUMSCRIPTION = re.compile(rf"(?:(?i:registro\s+de\s+im[óo]veis)|\bRI\b|\bRGI\b)\s+(?i:da)\s+(\d{{1,2}}\s*ª\s*(?i:circunscri[çc][ãa]o)"
                              rf"(?:\s+(?i:de)\s+{_CITY})?(?:\s*/\s*RJ\b)?)")


# Caixa's way, which other sites copy: "Matrícula: 469293 Ofício: 9."
_NUMBERED_OFFICE = re.compile(r"\bmatr[íi]cula(?:\(s\))?\s*:\s*[\d.]+(?:-[A-Z])?\s+of[íi]cio\s*:\s*0?(\d{1,2})\b", re.I)


def cartorio(text: str) -> str:
    text = " ".join(text.split())
    if m := _REGISTRY.search(text):
        return m.group(0)
    if found := cartorio_beside(text):
        return found
    offices = {m.group(1) for m in _NUMBERED_OFFICE.finditer(text) if int(m.group(1))}
    return f"{offices.pop()}º Ofício" if len(offices) == 1 else ""


def cartorio_beside(text: str) -> str:
    """The office named together with the matrícula, which is safe to take from a whole notice."""
    text = " ".join(text.split())
    for pattern in (*_BESIDE_MATRICULA, _CIRCUMSCRIPTION):
        if found := {m.group(1) for m in pattern.finditer(text)}:
            return found.pop() if len(found) == 1 else ""
    return ""


_OFFICE_NUMBER = re.compile(r"\b0?(\d{1,2})\s*(?:o\b\s*)?")
_OFFICE_KINDS = (("Circunscrição", r"circunscricao"), ("Ofício de Justiça", r"oficio de justica"),
                 ("Ofício", r"oficio|registro|\br\.?g\.?i\b|\bc?ri\b|\bsri\b|\bori\b|servico"))
# Everything a registry's name may hold besides its number and town.
_OFFICE_FILLER = set("oficio registro registros registral de do da dos das imoveis imovel geral rgi ri cri sri ori "
                     "circunscricao territorial cartorio servico justica comarca cidade capital estado rj o avaliacao"
                     .split())
_TOWN_ALIASES = {"campos": "Campos dos Goytacazes", "angra": "Angra dos Reis", "capital": geo.RIO}
# The registry offices of the towns listed in docs/matricula.md.
TOWN_OFFICES = {geo.RIO: set(range(1, 13)), "Niterói": {2, 4, 7, 9, 14, 15, 16}, "Duque de Caxias": {1, 3, 6, 7},
                "Nova Iguaçu": {2, 4, 5, 6, 8}, "São Gonçalo": {2, 3, 4, 6}}
# Elsewhere there is no list to check against, so only the low numbers a town plausibly has are published;
# the same bound holds for circunscrições, which are few.
LOW_OFFICES = {1, 2, 3}


def registry_office(cartorio: str, city: str = "") -> dict | None:
    """{"office", "city"} from any spelling of a cartório, or None unless both are certain."""
    name = text_norm(cartorio.replace("º", "o ").replace("°", "o ").replace("ª", "a "))
    name = re.sub(r"\bdo estado do rio(?: de janeiro)?\b", " ", name)
    numbers = re.findall(r"(?<![\d.,])0?(\d{1,2})\s*(?:o|a)\b", name)
    if len(set(numbers)) != 1 or not int(numbers[0]):
        return None
    number = int(numbers[0])
    rest = re.sub(r"(?<![\d.,])\d{1,2}\s*(?:o|a)\b", " ", name)
    named = set()
    towns = {text_norm(c): c for c in geo.CITIES} | _TOWN_ALIASES
    for spelled in sorted(towns, key=len, reverse=True):
        rest, hits = re.subn(rf"\b{spelled}\b", " ", rest)
        if hits:
            named.add(towns[spelled])
    if len(named) > 1:
        named.discard(geo.RIO)  # "Niterói - Rio de Janeiro": the second is the state
    if len(named) > 1 or set(re.findall(r"[a-z]+", rest)) - _OFFICE_FILLER:
        return None  # two towns, or a place or office this cannot read
    town = next(iter(named), "")
    if not town and city == geo.RIO:  # unnamed: certain only for the capital's own numbering
        town = city
    kind = next((label for label, p in _OFFICE_KINDS if re.search(p, name)), "")
    if not town or not kind or (town == geo.RIO and kind != "Ofício"):
        return None
    if number not in (LOW_OFFICES if kind == "Circunscrição" else TOWN_OFFICES.get(town, LOW_OFFICES)):
        return None
    if kind == "Circunscrição":
        return {"office": f"{number}ª Circunscrição de Registro de Imóveis", "city": town}
    office = "Ofício de Justiça" if kind == "Ofício de Justiça" else "Ofício de Registro de Imóveis"
    return {"office": f"{number}º {office}", "city": town}


# A registry's name as a bank of company records prints it: unaccented, capitalised word by word, cut at 50
# characters, sometimes split in the middle of a word.
_ACCENTED = {w.lower(): good for good in (
    "Ofício Cartório Serviço Imóveis Imóvel Justiça Único Município Circunscrição São Niterói Macaé Piraí Iguaçu "
    "Maricá Araruama Teresópolis Petrópolis Itaboraí Itaguaí Maringá").split()
    for w in (good.lower().translate(str.maketrans("íóçúãéáô", "iocuaeao")), good)}
# Every word a registry's name may hold besides its town; anything else is a place this cannot vouch for.
_NAME_WORDS = _OFFICE_FILLER | set(
    "notas nota notarial registral reg imov protestos protesto tabelionato unico municipio titulos documentos e "
    "distrito interdicoes tutelas pessoas civil".split())


def tidy_cartorio(raw: str, city: str = "") -> str:
    """The name in normal Portuguese, or "" when it names a place that is not in Rio de Janeiro state."""
    name = " ".join((raw or "").replace("¿", "").replace("\xad", "").split())
    name = re.sub(r"(\w)[-‐‑]\s+(\w)", lambda m: m[1] + m[2].lower(), name)
    cut = len(name) == 50
    for n, word in enumerate(("primeiro", "segundo", "terceiro"), 1):
        name = re.sub(rf"\b{word}(?= of[íi]cio\b)", f"{n}º", name, flags=re.I)
    name = re.sub(r"\b(\d{1,2})\s*(?:[Oo]\b|[º°]|\.(?=\s))", r"\1º", name)
    name = re.sub(r"\b(\d{1,2})[Aa]\b", r"\1ª", name)
    name = re.sub(r"\b(\d{1,2})(?= (?:of[íi]cio|servi[çc]o|registro|tabelionato)\b)", r"\1º", name, flags=re.I)
    name = re.sub(r"[^\W\d_]+", lambda m: _ACCENTED.get(m[0].lower(), m[0]), name)
    name = re.sub(r"\b(De|Da|Do|Das|Dos|E)\b", lambda m: m[1].lower(), name)
    name = re.sub(r"(?<=[/-] )Rj\b|(?<=/)Rj\b", "RJ", name)
    name = name[:1].upper() + name[1:]

    plain = text_norm(name.replace("º", " ").replace("ª", " ")).replace("-", " ")
    towns = {text_norm(c).replace("-", " "): c for c in geo.CITIES} | _TOWN_ALIASES | {
        "paracambi": "Paracambi", "campo dos goytacazes": "Campos dos Goytacazes"}  # the source's spellings
    named = []
    for spelled in sorted(towns, key=len, reverse=True):
        plain, hits = re.subn(rf"\b{spelled}\b", " ", plain)
        if hits and towns[spelled]:
            named.append(towns[spelled])
    words = plain.split()
    if cut:  # the end may be half a town ("Rio De") or half a word
        for n in (3, 2, 1):
            tail = " ".join(words[-n:])
            if any(t.startswith(tail) for t in (*towns, *_NAME_WORDS)):
                del words[-n:]
                break
    unknown = [w for w in re.findall(r"[a-z]+", " ".join(words)) if w not in _NAME_WORDS]
    if unknown:
        return ""
    if not cut:
        return name
    # Cut off: rebuild it from its number and town, if that is an office known to exist.
    numbers = set(re.findall(r"\b(\d{1,2})[ºª]", name))
    words = set(re.findall(r"[a-z]+", text_norm(name)))
    if len(numbers) == 1 and not words & {"notas", "tabelionato", "protestos"}:
        number = numbers.pop()
        town = next((t for t in named if t != geo.RIO), "") or (geo.RIO if named else city)
        if not named and re.search(r"Cidade do Rio", name):
            town = geo.RIO
        kind = "Ofício de Justiça" if re.search(r"Ofício de Justi", name) else "Ofício"
        if (office := registry_office(f"{number}º {kind} de {town}", city)) and office["city"] == town:
            return f"{office['office']} {'do' if town == geo.RIO else 'de'} {town}"
    return name


def case_number(text: str) -> str:
    for m in re.finditer(r"(?<!\d)\d{4,7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}(?!\d)", text):
        # "Av.17 indisponibilidade, processo ...": the case that froze the owner's assets sells nothing.
        if not (re.search(r"(?i)\b(?:indisponibilidade|arresto|arrolamento)\b[^;]{0,60}$", text[max(0, m.start() - 90):m.start()])
                or legal.suit_number(text, m.start())):
            return m.group(0)
    m = re.search(r"processo\s*(?:n[º°o]?\.?\s*)?:?\s*(\d{4}\.\d{3}\.\d{6}-\d)", text, re.I)
    return m.group(1) if m else ""


# ---- address parts ---------------------------------------------------------

_VENUE = re.compile(r"f[óo]rum|\bvara\b|leiloeir|escrit[óo]rio|erasmo\s+braga|comparecer|preg[ãa]o", re.I)
_UNITS = (("Apto", r"(?:apartamento(?:\s+residencial)?|apto\.?|apt\.?)"), ("Sala", r"sala(?:\s+comercial)?"),
          ("Loja", r"loja(?:\s+comercial)?"), ("Casa", r"casa(?:\s+residencial)?"), ("Bloco", r"(?:bloco|bl\.?)"),
          ("Quadra", r"(?:quadra|qd\.)"), ("Lote", r"(?:lote|lt\.)"))


def complement(text: str, venue_check: bool = False) -> str:
    parts = []
    for label, p in _UNITS:
        for m in re.finditer(rf"\b{p}\s*(?:de\s+)?(?:n(?:r\b|o\b|[º°])?\.?\s*:?\s*)?[“\"']?"
                             rf"(\d{{1,2}}\.\d{{3}}(?![\d,]|\s*m)|\d{{1,5}}[A-Za-z]?\b(?![.,]\d|\s*(?:m²|m2\b|quartos|vagas|pavimentos|andares|su[íi]tes|dormit))|"
                             rf"(?-i:[A-H])\b(?![\wÀ-ü]))", text, re.I):
            # "APARTAMENTO C/ 01 VAGA", "apartamento A venda": a lone letter there is not a unit.
            if m.group(1).isalpha() and label in ("Apto", "Sala", "Loja", "Casa") and not re.match(
                    r"\s*(?:[,;.)–-]|$)", text[m.end():]):
                continue
            if venue_check and _VENUE.search(text[max(0, m.start() - 80):m.end() + 60]):
                continue
            parts.append(f"{label} {m.group(1).replace('.', '')}")
            break
    return ", ".join(parts)


_OWN_UNIT = {"apartamento": ("Apto",), "casa": ("Casa",), "comercial": ("Sala", "Loja")}


def unit(current: str, kind: str, *texts: str) -> str:
    """`current`, completed with the unit a description states near its start ("sala comercial nº 606")."""
    own = _OWN_UNIT.get(kind)
    if not own or re.search(r"\b(Apto|Sala|Loja|Casa)\b", current):
        return current
    for t in texts:
        found = complement(t[:700], venue_check=True).split(", ")
        mine = [p for p in found if p.split(" ")[0] in own]
        if mine:
            block = [p for p in found if p.startswith("Bloco") and "Bloco" not in current]
            return ", ".join(p for p in (mine[0], *block, current) if p)
    # Further down, only a unit written with "nº" is surely the property's own.
    for t in texts:
        for label, p in _UNITS[:4]:
            m = label in own and re.search(rf"\b{p}\s+(?:n[º°]|n\.|no\b|nr\.?)\s*\.?\s*(\d{{1,2}}\.\d{{3}}|\d{{1,5}})\b", t, re.I)
            if m and not _VENUE.search(t[max(0, m.start() - 80):m.end() + 60]):
                return ", ".join(p for p in (f"{label} {m.group(1).replace('.', '')}", current) if p)
    return current


def cep(address: str, text: str) -> str:
    """Only the property's own postcode: the one in its address or right after its street name."""
    if m := re.search(r"(?<!\d)(\d{5})-?(\d{3})(?!\d)", address):
        return m.group(1) + m.group(2)
    street = re.match(r"\s*(?:Rua|Avenida|Av\.?|Estrada|Praça|Travessa|Alameda)\s+([^,;\d–-]{5,40})", address, re.I)
    if street:
        p = re.escape(street.group(1).strip()) + r".{0,120}?CEP\s*:?\s*(\d{2})\.?(\d{3})-?(\d{3})(?!\d)"
        if m := re.search(p, text, re.I):
            return "".join(m.groups())
    return ""


_SELLERS = {"ita[úu]": "Itaú", "santander": "Santander", "bradesco": "Bradesco", "banco do brasil": "Banco do Brasil",
            "caixa econ[ôo]mica": "Caixa", "banco inter": "Banco Inter", "banco pan": "Banco Pan",
            "daycoval": "Daycoval", "sicoob": "Sicoob", "sicredi": "Sicredi", "emgea": "Emgea", "banco safra": "Safra",
            "creditas": "Creditas", "btg pactual": "BTG Pactual", "petrobras": "Petrobras"}


def seller(text: str) -> str:
    """A bank or company named as the party selling."""
    for m in re.finditer(r"(?:comitente|vendedora?|credora?\s+fiduci[áa]ri[oa])\s*:?\s*(.{0,60})", text, re.I):
        for pattern, name in _SELLERS.items():
            if re.search(rf"\b(?:{pattern})\b", m.group(1), re.I):
                return name
    return ""


# ---- personal data ---------------------------------------------------------

_CPF = re.compile(r"(?<!\d)\d{3}\.?\d{3}\.?\d{3}-\d{2}(?!\d)")
_PARTIES = re.compile(
    r"\b(exequente|executad|autora?\b|r[ée]u\b|r[ée]\b|requer(?:ente|id)|devedor|credor|fiduciante|mutu[áa]ri|"
    r"esp[óo]lio|inventari|c[ôo]njuge|casad[oa]|solteir|divorciad|vi[úu]v|propriet[áa]ri|em\s+favor\s+de|"
    r"movid[ao]\s+p|em\s+face|ju[íi]z|dra?\.|sra?\.|cpf|herdeir|penhora|hipoteca|intimad|advogad|promitente|"
    r"em\s+nome\s+de|outorgad|adquirid[oa]\s+por|vs\.?\b|confronta|confina|sucessores|quem\s+de\s+direito|pertencente)", re.I)
_PHYSICAL = re.compile(r"m²|m2\b|metros|quartos?|su[íi]te|sala|cozinha|banheiro|vaga|varanda|andar|terreno|"
                       r"pavimento|elevador|pr[ée]dio|constru|frente|fundos|piscina|mobiliad", re.I)


def names_people(text: str) -> bool:
    return bool(_PARTIES.search(text) or _CPF.search(text))


def public_description(text: str, limit: int = 1500) -> str:
    """Only the sentences that describe the building, never ones that may name a person."""
    kept = [s.strip() for s in _sentences(" ".join(text.split()))
            if _PHYSICAL.search(s) and not _PARTIES.search(s) and not _CPF.search(s)
            and " x " not in s.lower() and len(s) < 500]
    return ". ".join(kept)[:limit]


# ---- everything ------------------------------------------------------------

def fill(x: Listing, *texts: str) -> Listing:
    """Fill the empty fields of `x` from the texts, most reliable first."""
    texts = [" ".join(t.split()) for t in texts if t]
    joined = " . ".join(texts)
    _fill_areas(x, texts)

    if x.kind not in ("terreno", "rural", "garagem", "comercial"):  # a former clinic has no bedrooms
        for t in texts:
            bedrooms, suites = rooms(t)
            if x.bedrooms is None and x.suites is None:
                x.bedrooms, x.suites = bedrooms, suites
            elif x.suites is None and suites and suites <= x.bedrooms and bedrooms in (None, x.bedrooms):
                x.suites = suites  # the page's own field gave the bedrooms, the text says how many are suites
    for attr, fn in (("parking", parking), ("commission", commission), ("matricula", matricula),
                     ("cartorio", cartorio), ("case_number", case_number), ("seller", seller),
                     ("financing", financing), ("fgts", fgts)):
        if getattr(x, attr) in (None, ""):
            value = next((v for t in texts if (v := fn(t)) not in (None, "")), None)
            # More than these is the building's count, not what comes with the lot.
            if attr == "parking" and value and value > (10 if x.kind in ("apartamento", "casa") else 20):
                value = None
            if value is not None:
                setattr(x, attr, value)
    for t in texts:
        for attr, value in facts.read(fold(t), x.kind, x.suites).items():
            if getattr(x, attr) in (None, ""):
                setattr(x, attr, value)
    if x.share is None:
        headline = share(x.title) or share(x.address)
        x.share = headline or next((v for t in texts if (v := share_on_sale(t))), None)
    foreign = legal.foreign_amounts(joined)
    for attr, value in debts(joined).items():
        if attr == "debt_iptu_amount" and value in foreign:
            continue
        if getattr(x, attr) in (None, ""):
            setattr(x, attr, value)
    for flag in flags(joined) + (["fracao"] if x.share else []):
        if flag not in x.flags:
            x.flags.append(flag)
    x.comprei = x.comprei or x.current_price or bool(
        re.search(r"(?i)comprei\.pgfn\.gov\.br/anuncio|plataforma comprei|\bno comprei\b", joined))
    x.complement = unit(x.complement or complement(x.address) or complement(x.title), x.kind, *texts)
    x.cep = x.cep or cep(x.address, joined)
    x.furnished = x.furnished or bool(re.search(r"(?<!não )(?<!não está )\bmobiliad[oa]s?\b", joined, re.I))
    x.luxury = x.luxury or bool(re.search(r"\balto\s+padr[ãa]o\b|\bde\s+luxo\b|\bluxuos[oa]", joined, re.I))
    return x
