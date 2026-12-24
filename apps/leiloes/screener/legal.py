"""Warnings that cloud a purchase, and figures that are not this property's, read from explicit wording."""
import re


# Warnings read from explicit wording about the lot; the text has no accents and is in lower case.
_APPEAL = (r"\b(?:consta[m]?|ha|existe[m]?)\b[^.;]{0,30}?\brecursos?\b[^.;]{0,30}?\bpendentes?\b"
           r"|\bpendem? de julgamento (?:o |a |os |as )?(?:recursos?|agravos?|apelac\w+)\b")
_POSSESSION = (r"\b(?:alegou|alega|alegam|reivindica[m]?|disputa[m]?)\b[^.;]{0,40}?\b(?:(?:manutencao n[ao]|direito (?:de|a)) )?"
               r"posse (?:d[oe]|sobre o) (?:imovel|bem)\b"
               r"|\b(?:tramita[m]?|consta[m]?|existe[m]?|ha)\b[^.;]{0,50}?\bacao de (?:usucapiao|(?:manutencao|reintegracao) "
               r"(?:de|na) posse)\b"
               r"|\bacao judicial\W{1,5}(?:reintegracao de posse|usucapiao)\b"
               r"|\b(?:reintegracao de posse|usucapiao)\b[^.;]{0,80}?\bem tramit")
_NOT_STATED = re.compile(r"\b(?:nao|nem|sem|caso|se|eventual\w*|inexist\w+|qualquer|eventuais)\b")
_INALIENABLE = re.compile(r"(?:\bgravad[oa]s? (?:com|pel[ao]s?) (?:as? )?clausulas?[^.;]{0,30}?"
                          r"|\bconsta[m]? (?:n[ao]|d[ao]) (?:av|r)\b[^;]{0,25}?)\binalienabilidade\b")
_INALIENABLE_REGISTRY = re.compile(r"\bclausulas? (?:vitalicias? )?de [^.;]{0,60}?\binalienabilidade\b")
_LIFTED = re.compile(r"(?:cancel\w+|extin\w+|baixa\w*)[^;]{0,150}?(?:inalienabilidade|clausulas? restritivas?)"
                     r"|inalienabilidade[^.;]{0,80}?\bcancelad")
_PART_SEIZED = (r"\bpenhora (?:em \d\D{0,3}?grau )?d[ae] (?:parte|fracao) ideal (?:correspondente a|de|equivalente a) "
                r"(?:1/[2-8]|2/3|3/4|\d{1,2} ?%) d[oe] (?:imovel|bem|apartamento|sala|casa|loja)\b")


# "fica penhorado tão somente a proporção de 25% do imóvel"
_ONLY_HELD = (r"\bpenhorad[oa] (?:tao )?(?:somente|apenas) (?:a )?(?:proporcao|fracao|parte)(?: ideal)? (?:de )?"
              r"(?:1/[2-8]|\d{1,2}(?:,\d+)? ?%) d[oe] (?:imovel|bem|apartamento|casa)\b")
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
    # Nothing that denies it, or that turns to a debt, may stand between the appraisal and its update.
    if re.search(r"\bavali\w+\b(?:(?!\b(?:nao|debito|divida|credito|saldo|condominio|cotas|iptu|execucao)\b)[^;]){0,220}?"
                 r"\b(?:sera|devera ser) atualizad[oa] (?:na|ate a|no) (?:data|dia) d[oa] (?:leilao|praca|hasta|pregao)\b", t):
        found.append("avaliacao_atualizada")
    # A seizure of a part says nothing about what is sold: it is not "fracao", only a reason to check. In a notice
    # such an entry is history as often as this sale; the matrícula is read for what still binds it.
    if registry and (re.search(_PART_SEIZED, t) or re.search(_ONLY_HELD, t) or re.search(_PERCENT_HELD, t) and not re.search(_WHOLE_SEIZED, t)):
        found.append("penhora_parcial")
    return found


def one_matter(t: str) -> bool:
    """True when the text shows that the lawsuit flagged is the one under appeal: one sentence names both, or
    they carry one case number. Otherwise they count as two."""
    number_of = r"\d{7}-?\d{2}\.?\d{4}\.?\d\.?\d{2}\.?\d{4}"
    appeals, suits = set(), set()
    for s in re.split(r";|\.(?=\s+[a-z])", t):
        appeal = bool(re.search(_APPEAL, s))
        suit = any(re.search(p, s) for p in (r"acao judicial", r"acao anulatoria", r"consta (?:a )?acao n"))
        if appeal and suit:
            return True
        if appeal:
            appeals |= set(re.findall(number_of, s))
        elif suit:
            suits |= set(re.findall(number_of, s))
    return bool(appeals & suits)


# "a fração correspondente a 1/2 (metade) do imóvel penhorado" is what a court puts up
SHARE_OF_SEIZED = (r"\ba fracao correspondente a (?:1/([2-8])|metade)\b ?(?:\(metade\) ?)?d[oe] (?:imovel|bem) penhorado")


# "avaliado em R$ 9.500.000,00, sendo atualizado na data de expedição do presente edital para R$ 11.517.487,47"
_RESTATED = (r"\b(?:avali\w+|valor atribuido)\b[^;]{0,200}?r\$ ?(\d[\d.]*,\d\d)[^;$]{0,120}?\b(?:atualizad[oa]|corrigid[oa])\b"
             r"[^;$]{0,70}?\b(?:para|perfaz)\b[^;$]{0,20}?r\$ ?(\d[\d.]*,\d\d)")


def restated(t: str) -> tuple[float, float] | None:
    """(the appraisal as first stated, the updated one) when a notice gives both."""
    found = {(number(a), number(b)) for a, b in re.findall(_RESTATED, t)}
    old, new = found.pop() if len(found) == 1 else (0, 0)
    return (old, new) if old and old < new < 2 * old else None


def restate(listing, old: float, new: float) -> None:
    """Show the updated appraisal the notice states. The minimums stay as published: a share of the new amount is a
    figure no source states, so a higher one is only a reason to check."""
    if not listing.appraisal or abs(listing.appraisal - old) > 1:
        return
    listing.appraisal = new
    for price in (listing.price_1, listing.price_2):
        share = price and round(price / old * 20) / 20  # courts set floors in steps of 5%
        if (share and 0.4 <= share <= 1 and abs(price / old - share) < 0.006 and new * share > price + 1
                and "preco_divergente" not in listing.flags):
            listing.flags.append("preco_divergente")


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
