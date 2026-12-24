"""Comparable form of a street name, shared by the ITBI file and the listings' addresses.

Exact matches only: spelling variants that are certain (abbreviations of the type of way and of titles, accents,
particles such as "de") are made equal on both sides, and nothing else. A street that does not match has no figure.
"""
import re

from . import text

_TYPES = {
    "rua": "r ru rua", "avenida": "av avn ave avda avenida", "estrada": "es est estr etr estrada",
    "travessa": "tv trv trav tr travessa", "praca": "pc pca prc pq praca", "praia": "pra pr praia",
    "ladeira": "lad ld ladeira", "largo": "lg lgo lrg largo", "alameda": "al alm alameda",
    "boulevard": "bl blv bulevar boulevard", "caminho": "cam caminho", "rodovia": "rod rodovia",
    "beco": "bec bc beco", "via": "via", "servidao": "srv serv servidao", "vila": "vil vila",
}
_TYPE = {short: name for name, words in _TYPES.items() for short in words.split()}

# The ITBI file abbreviates most titles; listings sometimes spell them out, and the other way round.
_WORDS = {
    "professor": "prof", "professora": "profa", "general": "gal", "gen": "gal", "engenheiro": "eng", "engen": "eng",
    "soldado": "sold", "marechal": "mal", "almirante": "almte", "alm": "almte", "visconde": "visc", "coronel": "cel",
    "tenente": "tte", "ten": "tte", "ministro": "minist", "min": "minist", "capitao": "cap", "sargento": "sarg",
    "sgt": "sarg", "senador": "senad", "sen": "senad", "conselheiro": "consel", "cons": "consel",
    "jornalista": "jorn", "comandante": "comte", "cmte": "comte", "monsenhor": "monsen", "mons": "monsen",
    "desembargador": "des", "desemb": "des", "doutor": "dr", "doutora": "dra", "presidente": "pres",
    "pres": "pres", "governador": "gov", "comendador": "comend", "embaixador": "embaix", "emb": "embaix",
    "deputado": "dep", "deput": "dep", "vereador": "ver", "veread": "ver", "brigadeiro": "brig",
    "prefeito": "pref", "marques": "marq", "santa": "sta", "santo": "sto", "junior": "jr", "arquiteto": "arq",
    "arquit": "arq", "padre": "pe", "maestro": "mto", "condessa": "condsa",
}
_PARTICLES = {"de", "da", "do", "das", "dos", "d"}


def key(name: str) -> str:
    """Key of a street name without a number, "" when it does not start with a type of way."""
    n = text.norm(name)
    n = re.sub(r"\([^)]*\)?", " ", n)  # ITBI notes such as "(ATOR)", sometimes cut off
    n = re.sub(r"\bn\s*[/.]\s*s(ra)?\b\.?|\bnossa senhora\b|\bnsra\b", " ns ", n)
    words = re.sub(r"[^a-z0-9]+", " ", re.sub(r"['`´’]", "", n)).split()
    if len(words) < 2 or words[0] not in _TYPE:
        return ""
    rest = [_WORDS.get(w, w) for w in words[1:]]
    rest = [w for i, w in enumerate(rest) if w not in _PARTICLES or i == len(rest) - 1]
    return " ".join([_TYPE[words[0]], *rest])


_AFTER_NAME = re.compile(r",|;|\s[-–—]\s|\b(?:n|no|num|numero)\b\s*[.º°]*\s*(?=\d|s/?n\b)|\bs/n\b")


def of_address(address: str) -> str:
    """Key of the street in a listing's address, "" when there is none."""
    name = _AFTER_NAME.split(text.norm(address))[0]
    # A trailing number is the door number, unless it is all the name there is ("Rua 5").
    name = re.sub(r"^(\S+\s+\S.*?)\s+\d[\d.]*[a-z]?\s*$", r"\1", name.strip(" ."))
    return key(name)


def door(number: str) -> str:
    """A street number in comparable form ("1.117" is "1117"), "" when there is none."""
    n = re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", str(number or "")).strip()
    m = re.match(r"0*([1-9]\d*)", n)
    return m[1] if m else ""


def number_of(address: str) -> str:
    """The street number in a listing's address, "" when there is none."""
    n = re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", text.norm(address))
    cut = _AFTER_NAME.search(n)
    if cut:
        # The number follows the name: ", 54", ", n. 54", "no 54". Anything else there is not a door number.
        m = re.match(r"[\s,;]*(?:(?:n|no|num|numero)\b\s*[.º°]*\s*)?(\d+)", n[cut.start():])
    else:
        m = re.match(r"\S+\s+\S.*?\s+(\d+)[a-z]?\s*$", n.strip(" ."))
    return door(m[1]) if m else ""
