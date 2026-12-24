"""Warnings that cloud a purchase, and figures that are not this property's, read from explicit wording."""
import re


# Warnings read from explicit wording about the lot; the text has no accents and is in lower case.
_APPEAL = (r"\b(?:consta[m]?|ha|existe[m]?)\b[^.;]{0,30}?\brecursos?\b[^.;]{0,30}?\bpendentes?\b"
           r"|\bpendem? de julgamento (?:o |a |os |as )?(?:recursos?|agravos?|apelac\w+)\b")
_POSSESSION = (r"\b(?:alegou|alega|alegam|reivindica[m]?|disputa[m]?)\b[^.;]{0,40}?\b(?:(?:manutencao n[ao]|direito (?:de|a)) )?"
               r"posse (?:d[oe]|sobre o) (?:imovel|bem)\b"
               r"|\b(?:tramita[m]?|consta[m]?|existe[m]?|ha)\b[^.;]{0,50}?\bacao de (?:usucapiao|(?:manutencao|reintegracao) "
               r"(?:de|na) posse)\b")
_NOT_STATED = re.compile(r"\b(?:nao|nem|sem|caso|se|eventual\w*|inexist\w+|qualquer|eventuais)\b")
_INALIENABLE = re.compile(r"(?:\bgravad[oa]s? (?:com|pel[ao]s?) (?:as? )?clausulas?[^.;]{0,30}?"
                          r"|\bconsta[m]? (?:n[ao]|d[ao]) (?:av|r)\b[^;]{0,25}?)\binalienabilidade\b")
_INALIENABLE_REGISTRY = re.compile(r"\bclausulas? (?:vitalicias? )?de [^.;]{0,60}?\binalienabilidade\b")
_LIFTED = re.compile(r"(?:cancel\w+|extin\w+|baixa\w*)[^;]{0,150}?(?:inalienabilidade|clausulas? restritivas?)"
                     r"|inalienabilidade[^.;]{0,80}?\bcancelad")
_PART_SEIZED = (r"\bpenhora (?:em \d\D{0,3}?grau )?d[ae] (?:parte|fracao) ideal (?:correspondente a|de|equivalente a) "
                r"(?:1/[2-8]|2/3|3/4|\d{1,2} ?%) d[oe] (?:imovel|bem|apartamento|sala|casa|loja)\b")


# Seizures and freezes of a percentage, with none of the whole: what is sold may be that share or all of it.
_PERCENT_HELD = (r"\b(?:penhora|indisponibilidade)\b[^.;]{0,30}?\b(?:de|sobre) \d{1,2},\d{1,2} ?% (?:\([^)]{0,60}\) )?"
                 r"d[oe] (?:imovel|bem|apartamento|casa)\b")
_WHOLE_SEIZED = r"\bpenhora (?:em \d\D{0,3}?grau )?d[oe] (?:imovel|apartamento)\b"


def _stated_clause(t: str, pattern: str) -> bool:
    return any(not _NOT_STATED.search(re.split(r"[.;:]", t[max(0, m.start() - 80):m.start()])[-1])
               for m in re.finditer(pattern, t))


def warnings(t: str, registry: bool = False) -> list[str]:
    """Flags for what clouds the purchase. `registry` reads a matrícula, which lists clauses bare."""
    found = []
    if not registry and _stated_clause(t, _APPEAL):
        found.append("recurso_pendente")
    if (_INALIENABLE.search(t) or registry and _INALIENABLE_REGISTRY.search(t)) and not _LIFTED.search(t):
        found.append("inalienabilidade")
    if not registry and _stated_clause(t, _POSSESSION):
        found.append("posse_disputada")
    if re.search(r"\bavaliacao (?:sera|devera ser) atualizada (?:na|ate a) data d[oa] (?:leilao|praca|hasta)\b", t):
        found.append("avaliacao_atualizada")
    # In a notice such an entry is history as often as this sale; the matrícula is read for what still binds it.
    if registry and (re.search(_PART_SEIZED, t) or (re.search(_PERCENT_HELD, t) and not re.search(_WHOLE_SEIZED, t))):
        found.append("fracao")
    return found


def two_matters(t: str) -> bool:
    """True when the lawsuit flagged has its own case number, apart from the appeals'."""
    number_of = r"\d{7}-?\d{2}\.?\d{4}\.?\d\.?\d{2}\.?\d{4}"
    appeals, suits = set(), set()
    for s in re.split(r";|\.(?=\s+[a-z])", t):
        if re.search(_APPEAL, s):
            appeals |= set(re.findall(number_of, s))
        elif any(re.search(p, s) for p in (r"acao judicial", r"acao anulatoria", r"consta (?:a )?acao n")):
            suits |= set(re.findall(number_of, s))
    return bool(appeals and suits - appeals)


def number(s: str) -> float:
    return float(s.replace(".", "").replace(",", "."))


def foreign_amounts(text: str) -> set[float]:
    """IPTU totals printed beside another property's municipal registration: a passage pasted from elsewhere."""
    numbers = [(m.start(), re.sub(r"\D", "", m.group(0)))
               for m in re.finditer(r"(?<![\d.])\d\.\d{3}\.?\d{3}-\d(?!\d)", text)]
    found = set()
    for m in re.finditer(r"(?i)d[ée]bitos?\s+d[eo]\s+IPTU\b[^$]{0,120}?R\$\s*([\d.]+,\d{2})", text):
        before = [n for at, n in numbers if at < m.start()]
        if before and before[-1] != before[0]:
            found.add(number(m.group(1)))
    return found
