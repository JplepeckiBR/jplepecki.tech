"""Pure parsing helpers shared by the scrapers."""
import re
import unicodedata

from . import legal

NEIGHBOURHOODS = ("Barra da Tijuca", "Leblon", "Ipanema")


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    return " ".join("".join(c for c in s if not unicodedata.combining(c)).lower().split())


def money(s: str) -> float | None:
    m = re.search(r"R\$\s*([\d.]+(?:,\d{1,2})?)", s or "")
    if not m:
        return None
    return float(m.group(1).replace(".", "").replace(",", ".")) or None


def date_time(s: str) -> str:
    m = re.search(r"(\d{2})/(\d{2})/(\d{4})(?:\D{1,8}?(\d{1,2})[:h](\d{2}))?", s or "")
    if not m:
        return ""
    d, mo, y, h, mi = m.groups()
    return f"{y}-{mo}-{d}" + (f" {int(h):02d}:{mi}" if h else "")


# Street names that contain a neighbourhood name but usually sit elsewhere.
_FALSE_FRIENDS = re.compile(
    r"\b(rua|avenida|av\.?|estrada|praca|travessa|alameda)\s+(da |do |de )?(barra da tijuca|leblon|ipanema)\b"
    r"|\b(barao|conde|marques) (da |de |do )?(leblon|ipanema)\b"
)


# An address that names one of these, and no target, is somewhere else.
_ELSEWHERE = re.compile(
    r"\b(copacabana|botafogo|flamengo|centro|gavea|lagoa|jardim botanico|sao conrado|recreio|jacarepagua|"
    r"tijuca|maracana|meier|leme|laranjeiras|niteroi|cabo frio|buzios|angra dos reis|petropolis)\b"
)


def neighbourhood(*texts: str) -> str:
    """First text that names a target neighbourhood wins, so pass the most reliable one first."""
    for text in texts:
        t = _FALSE_FRIENDS.sub(" ", norm(text))
        found = [n for n in NEIGHBOURHOODS if re.search(rf"\b{norm(n)}\b", t)]
        if not found and re.search(r"\b(lucio costa|sernambetiba|jardim (de )?marapendi)\b", t):
            found = ["Barra da Tijuca"]
        if found:
            return found[0]
        if text is texts[0] and _ELSEWHERE.search(t):
            return ""
    return ""


# "e o respectivo terreno" describes a building's plot, not a property that is land.
_ITS_LAND = re.compile(r"\bsito (a|na|no|em) |\bsitio (a|na|no) |\b(respectivo|seu|correspondente)\s+(\w+\s+){0,3}terreno|\b(fracao|parte)( ideal)?( de [\d./,]+)? "
                       r"(do|no) (respectivo )?terreno|\bdominio( util)? do terreno")
# A building's name, and what else stands in it, are not what the unit is.
_ITS_BUILDING = re.compile(r"\bcentro comercial\b|\bpredio (de uso )?misto\b[^.;]*")


def kind(*texts: str) -> str:
    patterns = (
        ("apartamento", r"\b(apartamentos?|apto?\.?|cobertura|flat|apart[- ]?hotel)\b"),
        ("casa", r"\b(casas?|mansao|sobrado|residencia)\b"),
        ("terreno", r"\b(terrenos?|lote de terreno|gleba|area de terra)\b"),
        ("rural", r"\b(sitios?|fazendas?(?! (publica|nacional|municipal|estadual))|chacaras?|(imovel|area) rural)\b"),
        ("garagem", r"\b(vagas?|box)( \w+){0,2} (de |na )?garagem\b|^vagas?\b"),
        ("comercial", r"\b(unidade bancaria|agencia bancaria|salas? comercia(l|is)|salas?|lojas?|predios?|galpao|galpoes|conjunto comercial|"
                      r"andar comercial|ponto comercial|sobrelojas?|imovel comercial|hotel|pousada)\b"),
        ("outro", r"\bfracao\b"),
    )
    for text in texts:
        t = _ITS_BUILDING.sub(" ", _ITS_LAND.sub(" ", norm(text)))
        hits = [(m.start(), k) for k, p in patterns if (m := re.search(p, t))]
        if hits:
            return min(hits)[1]  # the word that appears first describes the property
    return "outro"


# Only explicit statements count. Edital boilerplate ("caso esteja ocupado...") stays unknown.
_CONDITIONAL = re.compile(r"(?<!-)\b(caso|se|eventual|eventualmente|na hipotese)\b[^.;]*(ocupad|desocupa)[^.;]*")
_FREE = re.compile(r"\b(imovel|apartamento|casa|unidade)?\s*(esta |encontra-se |se encontra )?"
                   r"(desocupad[oa]|livre e desocupad[oa]|vazi[oa])\b"
                   r"|\b(esta|encontra-se|se encontra) vag[oa]\b")
_BUSY = re.compile(r"(\b(imovel|apartamento|casa|unidade|bem)\s+(esta |encontra-se |se encontra )?ocupad[oa]\b"
                   r"|\bocupad[oa] (por|pelo|pela)\b|\bsituacao[: ]+ocupad[oa]\b|^ocupad[oa]$"
                   r"|\brecusa d[oa]s? ocupantes? d[oa] (imovel|apartamento|casa)\b"
                   r"|[-(|]\s*ocupad[oa]\b|\bobrigatoriamente locad[oa]\b|(?:^|[.,;|]\s*)ocupado(?=\s*(?:[.;,|]|$)))")


# Someone living in or renting the property. Past tenses, "residente e domiciliado" and addresses do not match.
_AT = r"(?:n[oa]|neste|nesta|nesse|nessa) (?:(?:referid|mencionad|mesm|dit)[oa] )?"
_PLACE = r"(?:local|imovel|apartamento|casa|unidade)\b(?!\s*,?\s*(?:n[o°º.]|\d|d[ao] rua|na rua|situad|localizad|vizinh|ao lado))"
_HOME = r"(?:imovel|apartamento|apto|casa|cobertura|unidade|sala|loja|bem)"
_LIVES = re.compile(
    rf"\b(?:reside|residem|residindo|mora|moram|morando) {_AT}{_PLACE}"
    rf"|\bmoradores\b[^.;]{{0,40}}?\b(?:viajando|em viagem)\b"  # people who live there, only away
    rf"|\b(?:{_HOME}|local)\b[^.;]{{0,30}}?(?:\be|serve de|serve como|utilizad[oa] como) (?:a )?(?:residencia|moradia) d[eoa]s?\b"
    rf"|\b{_HOME}\b[^.;,]{{0,30}}?\b(?:locad|alugad)[oa] (?:a|ao|para|pelo|pela|por)\b"
    rf"|\b(?:{_HOME}\b[^.;,]{{0,30}}?)?\besta (?:atualmente )?(?:locad|alugad)[oa]\b")
_ABBREVIATION = re.compile(r"\b(sr|sra|srs|sras|srta|dr|dra|exmo|exma|id|fls|art|av|ed|apt|apto|[a-z])\.")
_IF = re.compile(r"\b(?:caso|se|eventual\w*|hipotese|porventura|pode\w*|podera\w*|quando|ainda que|mesmo que|desde que)\b")
_DENIAL = re.compile(r"\b(?:nao|nem|ninguem|nunca|jamais|tampouco|deix\w+)\b")
# Somebody else's home, or somebody who only looks after the place.
# A doorman who is only reporting is no "somebody else's home".
_INFORMANT = re.compile(r"\b(?:pel[oa]|segundo [oa]) (?:porteir[oa]|zelador\w*|sindic[oa])\b"
                        r"|\binformad[oa] pel[oa] [^.;]{0,60}?\b(?:porteir[oa]|zelador\w*)\b"
                        r"|\b(?:porteir[oa]|zelador\w*)\b(?=[^.;]{0,30}?\b(?:inform|declar|disse|relat))")
_OTHERS = re.compile(r"\b(?:vizinh\w+|porteir[oa]|zelador\w*|caseir[oa]|vigia)\b")


_CLAUSE = re.compile(r"\b(?:eis que|pois|porque|ja que|uma vez que)\b|:")


def residence(text: str) -> str:
    """"ocupado" when the text says somebody lives in or rents the property, "negado" when it says somebody does
    not, "" when it says neither. Who it is stays here: only this word leaves."""
    t = _ABBREVIATION.sub(r"\1", norm(text))
    t = re.sub(r"\b(?:se encontra|encontra-se|encontrando-se|acha-se|se acha)\b", "esta", t)
    t = re.sub(r"\b(?:se encontram|encontram-se|acham-se|se acham)\b", "estao", t)
    found = ""
    for s in re.split(r"[.;!?|]", t):
        conditional, others = _IF.search(s), _OTHERS.search(_INFORMANT.sub(" ", s))
        for clause in _CLAUSE.split(s):  # "X does not live there, as the flat is let" denies only X's living there
            if m := _LIVES.search(clause):
                if _DENIAL.search(clause[:m.end()]):
                    return "negado"  # it outweighs any statement to the contrary: the two cannot both be trusted
                if not conditional and not others:
                    found = "ocupado"
    return found


# "será desocupado assim que vendido" says it is not empty yet.
_TO_COME = re.compile(r"\b(?:sera|seja|devera ser|devendo ser|a ser|para ser|sendo|serao) (?:livre e )?(?:desocupad|vazi)\w*")


def occupancy(*texts: str) -> str:
    if any(legal.invaded(norm(t)) for t in texts):
        return "ocupado"
    lived = {residence(t) for t in texts} - {""}
    if lived == {"ocupado"}:  # against a statement that it is empty, the matter is unknown
        return "desconhecido" if any(_FREE.search(_TO_COME.sub(" ", _CONDITIONAL.sub(" ", norm(t)))) for t in texts) else "ocupado"
    for text in texts:
        t = _TO_COME.sub(" ", _CONDITIONAL.sub(" ", norm(text)))
        if _BUSY.search(t):
            return "ocupado"
        if _FREE.search(t):
            return "livre"
    return "desconhecido"
