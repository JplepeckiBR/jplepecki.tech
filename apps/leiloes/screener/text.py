"""Pure parsing helpers shared by the scrapers."""
import re
import unicodedata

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
        ("comercial", r"\b(salas? comercia(l|is)|salas?|lojas?|predios?|galpao|galpoes|conjunto comercial|"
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
                   r"|[-(|]\s*ocupad[oa]\b|\bobrigatoriamente locad[oa]\b|(?:^|[.,;|]\s*)ocupado(?=\s*(?:[.;,|]|$)))")


def occupancy(*texts: str) -> str:
    for text in texts:
        t = _CONDITIONAL.sub(" ", norm(text))
        if _BUSY.search(t):
            return "ocupado"
        if _FREE.search(t):
            return "livre"
    return "desconhecido"
