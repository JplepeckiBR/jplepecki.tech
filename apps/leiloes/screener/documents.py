"""Read editais and matrículas and fill the fields the listing page left empty.

Rules, not a model: pdftotext, then Tesseract for pages without a usable text layer, then regex.
A wrong value is worse than an empty one, so anything ambiguous is left out.

These documents name debtors, owners and spouses. Text and PDFs live only in a temporary
directory; the cache holds nothing but the extracted numbers, codes and a registry office.
"""
import hashlib
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from . import facts, legal, registry_copy
from .http import Blocked, Missing
from .models import Listing
from .text import residence

log = logging.getLogger(__name__)

VERSION = 11  # bump when the extraction rules change, so cached results are recomputed
MAX_BYTES = 60 * 1024 * 1024
MAX_PAGES = 60  # pages of one PDF that are read at all
MAX_OCR_PAGES_PER_DOC = 16
DEFAULT_SECONDS = 1200  # env LEILOES_DOC_SECONDS
DEFAULT_OCR_PAGES = 250  # env LEILOES_DOC_OCR_PAGES
REFRESH_DAYS = 7
RETRY_DAYS = 1

PRIORITY = (
    "barra da tijuca", "recreio dos bandeirantes", "joa", "sao conrado", "itanhanga", "leblon", "ipanema",
    "lagoa", "gavea", "jardim botanico", "copacabana", "botafogo", "flamengo", "tijuca", "icarai",
)

# ---------------------------------------------------------------- text helpers

_ORDINALS = str.maketrans({"º": "o", "°": "o", "ª": "a", "²": "2"})


def fold(s: str) -> str:
    """Lower case without accents, keeping one character per character so offsets still match."""
    return "".join(unicodedata.normalize("NFKD", c)[0] for c in s.translate(_ORDINALS)).lower()


def clean(text: str) -> str:
    text = re.sub(r"-\n(?=[a-zà-ú])", "-", text)
    text = re.sub(r"(\d{7}-)\s+(?=\d{2}\.\d{4})", r"\1", text)  # a case number broken across lines
    return " ".join(text.split())


def number(s: str) -> float:
    s = s.strip(" .,")
    if "," in s:
        return float(s.replace(".", "").replace(",", "."))
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        return float(s.replace(".", ""))
    return float(s)


MAX_PARKING = 6  # more than this on one unit is a misread
_WORDS = {"um": 1, "uma": 1, "dois": 2, "duas": 2, "tres": 3, "quatro": 4, "cinco": 5, "seis": 6,
          "sete": 7, "oito": 8}
_COUNT = r"\b(\d{1,2}|um|uma|dois|duas|tres|quatro|cinco|seis|sete|oito)\b\s*(?:\([^)]{1,12}\)\s*)?"
_MONEY = r"r\$\s*(\d{1,3}(?:\.\d{3})*(?:,\d{1,2})?(?!\d)|\d+(?:,\d{1,2})?)"
_SENTENCE = re.compile(r"(?<=[a-z0-9)%\"])\s?[.;]-?\s+(?=[a-z0-9(\"“])|;\s*")
_ABBREVIATION = re.compile(r"\b(art|arts|n|no|fls|fl|av|r|dr|dra|sr|sra|exmo|ltda|inc|dec|lt|qd|apto|ap|bl|cf|est|trav)\.(?=\s)")


def sentences(folded: str) -> list[str]:
    return _SENTENCE.split(_ABBREVIATION.sub(r"\1 ", folded))


def _only(values) -> object | None:
    """The value when the document states exactly one, else nothing."""
    found = set(values)
    return found.pop() if len(found) == 1 else None


# ---------------------------------------------------------------- which part is about this lot

_STREET = re.compile(
    r"\b(?:rua|r\.|avenida|av\.?|estrada|estr\.?|travessa|praca|alameda|rodovia|ladeira|boulevard)\s+"
    r"([a-z0-9' .]{3,70}?)\s*(?:,|-|–|\bn(?:o|\.|umero)+\s*(?=\d)|(?=\b\d{1,5}\b)|$)")
_TITLES = {"das", "dos", "rua", "avenida", "doutor", "doutora", "professor", "professora", "general", "coronel", "capitao",
           "engenheiro", "senador", "deputado", "ministro", "almirante", "marechal", "conde", "barao",
           "visconde", "marques", "santa", "santo", "nossa", "senhora", "presidente", "governador",
           "embaixador", "comandante", "major", "tenente", "padre", "dona"}
_UNIT = re.compile(r"\b(?:apto?\.?|apartamento|ap\.|sala|loja|casa|unidade|cobertura)\s*(?:no?\.?\s*)?(\d{1,5})\b")


def anchor(listing: Listing) -> tuple[list[str], str, str]:
    """(distinctive words of the street, street number, unit) as the listing states them."""
    address = fold(" ".join((listing.address, listing.complement)))
    m = _STREET.search(address)
    words, num = [], ""
    if m:
        words = [w for w in re.findall(r"[a-z]{3,}", m.group(1)) if w not in _TITLES]
        n = re.match(r"\s*(?:no?\.?\s*|numero\s*)?(\d{1,3}(?:\.\d{3})|\d{1,5})\b", address[m.end():])
        num = n.group(1).replace(".", "") if n else ""
    unit = _UNIT.search(address[m.end():] if m else address)
    return words, num, unit.group(1) if unit else ""


def _stem(word: str) -> str:
    """Spelling varies in the last letter ("Cavalcanti", "Cavalcante")."""
    return rf"\b{word[:-1]}\w?\b" if len(word) >= 7 else rf"\b{word}\b"


def _mentions(folded: str, listing: Listing) -> bool:
    words, num, unit = anchor(listing)
    if not words:
        return False
    if not re.search(_stem(words[-1]), folded):
        return False
    plain = re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", folded)
    if num and not re.search(rf"\b0*{num}\b", plain):
        return False
    return not unit or bool(re.search(rf"\b0*{unit}\b", plain))


def _opening_unit(block: str, listing: Listing) -> bool | None:
    """Whether the unit a block opens with is this listing's; None when it opens with none."""
    unit = anchor(listing)[2]
    named = _UNIT.search(re.sub(r"(?<=\d)\.(?=\d{3}\b)", "", fold(block[:150])))
    return named.group(1).lstrip("0") == unit.lstrip("0") if unit and named else None


_BLOCK_START = re.compile(
    r"(?<![\w.,/])0?\d\)\s*(?=(?:apartamento|apto|sala|casa|loja|terreno|lote|imovel|cobertura)\b)|"
    r"\bauto de (?:re)?(?:avaliacao|penhora)\b|\b(?:lote|bem|item)\s*(?:no?\.?\s*)?0?\d{1,2}\s*[:)\-–—]\s"
    r"|\bcertifico e dou fe\b|\bcertidao \(fls"
    r"|(?<!do )(?<!bem )\bimovel\s*(?:\d{1,2}\s*)?:(?!\s*r\$)|\bdo (?:primeiro|segundo|terceiro) imovel\b")
_GENERAL = re.compile(r"\bcondicoes gerais\b|\bcondicoes d[ao] (?:alienacao|leilao|arrematacao|venda)\b"
                      r"|\bas certidoes referentes\b|\bdos lances\b")


def matriculas_in(folded: str) -> list[str]:
    """Property registry numbers stated in the text (not staff, auctioneer or tax numbers)."""
    found = []
    for m in re.finditer(r"\bmatricula(?!-mae)(?:d[oa]s?)?\b(?!\s*-?\s*mae)\s*(?:imobiliaria\s*)?(?:sob\s*)?(?:o\s*)?"
                         r"(?:(?:n\.\s?o\.?|no?\.?|numero)\s*)*[:\-]?\s*(\d{1,3}(?:\.\d{3})+|\d{3,7})(?![\d\-/])(?!\.\d)", folded):
        before = folded[max(0, m.start() - 90):m.start()]
        if re.search(r"predial|iptu|jucerja|junta comercial|leiloeir|servidor|oficial|chefe|funesbom|cbmerj"
                     r"|matricula-mae|substituto|escrevente", before):
            continue
        value = m.group(1).replace(".", "").lstrip("0")
        if 3 <= len(value) <= 7:
            found.append(value)
    for m in re.finditer(r"\bmatriculad[oa]s? (?:junto [^,.;]{0,60}?)?sob (?:o )?(?:(?:no?\.?|numero) )?"
                         r"(\d{1,3}(?:\.\d{3})+|\d{3,7})\b(?![\-/])", folded):
        if not re.search(r"jucerja|junta|leiloeir|predial|iptu", folded[max(0, m.start() - 90):m.end()]):
            found.append(m.group(1).replace(".", "").lstrip("0"))
    return found


def parent_matriculas(folded: str) -> set[str]:
    return {m.group(1).replace(".", "") for m in re.finditer(
        r"\bloteamento\b[^;]{0,90}?\bmatricula\b\D{0,15}?(\d{1,3}(?:\.\d{3})+|\d{3,7})", folded)}


def select(text: str, listing: Listing) -> tuple[str | None, bool]:
    """(passage about this lot, whether the document covers several). No passage when unsure."""
    folded = fold(text)
    words = anchor(listing)[0]
    if words and not any(re.search(_stem(w), folded) for w in words):
        return None, False  # the linked file does not even name the street: not about this lot
    lots = set(re.findall(r"\blote\s*(?:no?\.?\s*)?0*(\d{1,3})\s*[:\-–—]\s", folded))
    matriculas = set(matriculas_in(folded))
    if len(matriculas) <= 1 and len(lots) <= 1:
        return text, False
    starts = [m.start() for m in _BLOCK_START.finditer(folded)]
    if not starts:
        return None, True
    general = [m.start() for m in _GENERAL.finditer(folded)]
    chosen = []
    for i, start in enumerate(starts):
        end = starts[i + 1] if i + 1 < len(starts) else len(text)
        end = min([g for g in general if start < g < end] + [end])
        block = folded[start:end]
        own = set(matriculas_in(block))
        if len(own) > 1:
            continue
        if (listing.matricula and listing.matricula.split("-")[0] in own) or _mentions(block, listing):
            chosen.append((text[start:end], own))
    # A long last block can mention this unit in passing. Once one block opens with this unit, a block that
    # opens with another is that one's; a block that opens with none (an appraiser's report) stays.
    opens = [_opening_unit(block, listing) for block, _ in chosen]
    if True in opens:
        chosen = [c for c, mine in zip(chosen, opens)
                  if mine is not False or (listing.matricula and listing.matricula.split("-")[0] in c[1])]
    if not chosen or len(set().union(*(own for _, own in chosen))) > 1:
        return None, True
    return " ".join(block for block, _ in chosen), True


# ---------------------------------------------------------------- fields

_ROOM_NOISE = re.compile(r"\b(?:quartos?|dormitorios?|wc|banheiros?) (?:de |para )?(?:empregad|servico)\w*"
                         r"|\bdependencias?[^.;]{0,40}")


def _counts(folded: str, noun: str) -> int | None:
    values = []
    for m in re.finditer(_COUNT + rf"(?:amplos? |otim[oa]s? )?(?:{noun})\b", folded):
        if re.search(r"\b(?:das|dos|total de|possui ao todo|empreendimento (?:com|tera|possui))\s*$",
                     folded[max(0, m.start() - 40):m.start()]):
            continue  # the building's spaces, not this unit's
        values.append(int(m.group(1)) if m.group(1).isdigit() else _WORDS[m.group(1)])
    n = _only(values)
    return n if n and 0 < n <= 12 else None


_AREA = r"(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)\s*(?:m2|m\b|metros quadrados)"
_BUILT = (
    r"\barea\s+(?:real\s+)?(?:(?:privativa|edificada|construida|util)\s+)(?:(?:privativa|edificada|construida|util|total)\s+)*(?:de|:|e de|com)?\s*(?:aproximadamente\s+|cerca de\s+)?" + _AREA,
    _AREA + r"\s*(?:\([^)]{1,60}\)\s*)?de\s+area\s+(?:real\s+)?(?:privativa|edificada|construida|util)",
)


def areas(folded: str, kind: str) -> dict:
    out = {}
    built = [number(m.group(1)) for p in _BUILT for m in re.finditer(p, folded)]
    if not built and kind in ("apartamento", "comercial", "outro"):
        for m in re.finditer(r"\bcom (?:a )?area de\s+" + _AREA, folded):
            if not re.search(r"terreno|lote|comum|condominio", folded[max(0, m.start() - 60):m.start()]):
                built.append(number(m.group(1)))
    value = _only(built)
    largest = 2_000 if kind == "apartamento" else 100_000
    if value and 8 <= value <= largest and kind != "terreno":
        out["area_private"] = value
    total = _only(number(m.group(1)) for m in re.finditer(
        r"\barea total (?:da unidade|do (?:apartamento|imovel|apto))\s*(?:de|:)?\s*" + _AREA, folded))
    if total and 8 <= total <= 100_000:
        out["area_total"] = total
    if kind in ("casa", "terreno", "rural"):
        land = [number(m.group(1)) for p in (
            r"\barea (?:do|de) (?:terreno|lote)\s*(?:de|:|e de|com)?\s*(?:aproximadamente\s+)?" + _AREA,
            r"\b(?:terreno|lote)(?: de terreno)?,? (?:com|medindo)(?: uma| a)? area (?:total )?de\s+(?:aproximadamente\s+)?" + _AREA,
            _AREA + r"\s*de\s+(?:area de )?terreno\b") for m in re.finditer(p, folded)]
        value = _only(land)
        if value and 20 <= value <= 100_000_000:
            out["area_land"] = value
    return out


def rooms(folded: str) -> dict:
    t = _ROOM_NOISE.sub(" ", folded)
    out = {}
    if n := _counts(t, r"quartos?(?! de hotel)|dormitorios?"):
        out["bedrooms"] = n
    # "1 quarto, 1 suite" lists the suite apart from the bedrooms: the total is then not stated
    for m in re.finditer(r"\bsuites?\b", t):
        before = t[max(0, m.start() - 45):m.start()]
        if not re.search(r"(?:\bsendo|\bdos quais|\bum deles|\buma delas|\()[^,;.]{0,20}$"
                         r"|(?:quartos?|dormitorios?) (?:sociais )?com (?:\S+ )?$", before):
            out.pop("bedrooms", None)
            if re.search(r"(?:quartos?|dormitorios?)", t):
                break
    if (n := _counts(t, r"suites?")) and not re.search(r"\bmais " + _COUNT + "suites?", t):  # listed floor by floor
        if n <= out.get("bedrooms", n):
            out["suites"] = n
    spaces = _counts(t, r"vagas?(?: de (?:garagem|estacionamento)| na garagem| para (?:guarda de )?(?:auto|veiculo|carro)\w*)")
    if spaces and spaces <= MAX_PARKING and not re.search(r"\b0 a \d+ vagas", t):
        out["parking"] = spaces
    return out


_OFFICE_WORDS = {"primeiro": 1, "segundo": 2, "terceiro": 3, "quarto": 4, "quinto": 5, "sexto": 6,
                 "setimo": 7, "oitavo": 8, "nono": 9, "decimo": 10, "decimo primeiro": 11, "decimo segundo": 12}
_OFFICE = re.compile(
    r"(?:(?<![-./\d])\b(?:0(?=[1-9]\s*\.?\s*o\b))?([1-9]\d?)\s*\.?\s*[oa]?\s*\.?\s*|\b(decimo primeiro|decimo segundo|primeiro|segundo|terceiro|quarto|quinto"
    r"|sexto|setimo|oitavo|nono|decimo)\s+)"
    r"(?:(?:oficio|servico|cartorio)(?: registral)?\s*(?:do|de)?\s*(?:registro (?:geral )?(?:de )?)?imoveis"
    r"|(?:oficio|servico) (?:do|de) (?:r\.?g\.?i\b|ri\b)|r\.?g\.?i\b|registro (?:geral )?de imoveis|ri\b)")


def cartorio(folded: str) -> str:
    n = _only(int(m.group(1)) if m.group(1) else _OFFICE_WORDS[m.group(2)] for m in _OFFICE.finditer(folded))
    return f"{n}º Ofício de Registro de Imóveis" if n and 0 < n <= 20 else ""


_CASE = re.compile(r"\b\d{7}-\d{2}\.\d{4}\.\d\.\d{2}\.\d{4}\b")

_CONDITIONAL = re.compile(r"\b(caso|se|eventual\w*|hipotese|porventura|poder[ae]o?|caber[a]|correr[a]o?"
                          r"|arrematantes?|interessados|desocupacao|ainda que|mesmo que|quando)\b")
_THING = r"(?:imovel|apartamento|apto|casa|unidade|bem|sala|loja|cobertura)"
_BUSY = re.compile(
    rf"\b(?:encontra|encontrava|esta|estava|estando|achase|acha)\s*(?:-se )?(?:atualmente )?ocupad[oa]\b"
    rf"|\b{_THING}\b[^.;]{{0,40}}?(?<!nao )\bocupad[oa] (?:por|pelo|pela)\b|\b{_THING} ocupad[oa]\b"
    r"|\b(?:situacao|ocupacao|estado de ocupacao|status)\s*[:\-–]\s*ocupad[oa]\b"
    rf"|\b(?:indic\w+|constat\w+|inform\w+)[^.;]{{0,40}}?\bocupacao do {_THING}\b"
    r"|\brecusa d[oa]s? ocupantes? d[oa] (?:imovel|apartamento|casa)\b")
_FREE = re.compile(
    rf"\b{_THING}\b[^.;]{{0,40}}?\b(?:desocupad[oa]|vazi[oa])\b|\blivre e desocupad[oa]\b"
    r"|\b(?:situacao|ocupacao|estado de ocupacao|status)\s*[:\-–]\s*(?:desocupad[oa]|livre|vazi[oa])\b"
    r"|\b(?:encontra-se|se encontra|esta|estava) (?:desocupad[oa]|vazi[oa])\b")


def occupancy(folded: str) -> str:
    lived = residence(folded)
    found = {"ocupado"} if lived == "ocupado" or legal.invaded(folded) else set()
    for s in sentences(folded):
        if "ocupa" not in s and "vazi" not in s and "resid" not in s and "mora" not in s:
            continue
        s = re.sub(r"\b(?:se encontra|encontra-se|encontrando-se|acha-se|se acha)\b", "esta", s)
        if _CONDITIONAL.search(s) or re.search(r"\bnao (?:esta|estava) (?:des)?ocupad", s):
            continue
        if _BUSY.search(s):
            found.add("ocupado")
        elif _FREE.search(s):
            found.add("livre")
    if lived == "negado" and found == {"ocupado"}:
        return ""
    return found.pop() if len(found) == 1 else ""


_SUBROGATED = re.compile(r"sub-?\s?roga")
_TAX = re.compile(r"\biptu\b|\btributari|\btributos?\b|\bfiscais\b|\bart(?:igo|\.)?\s*130\b")
_CONDO = re.compile(r"\bcondomini(?:o|ais|al)\b|\bpropter[\s-]*rem\b|\bcotas\b")
_REMAINDER = re.compile(r"\b(?:remanescente|saldo devedor|excedente|que exceder\w*|nao (?:for|seja|sendo) suficiente"
                        r"|insuficien\w+|nao cobert\w+|ate o limite)\b")
_BUYER = re.compile(
    r"\b(?:arrematante|comprador|adquirente)\b[^.;]{0,80}?\b(?:arcar\w*|respons\w+|pagar\w*|pagamento|quitar\w*|quitacao)"
    r"\b[^.;]{0,100}?\b(?:debitos?|dividas?|cotas|iptu|condomini\w+)"
    r"|\b(?:debitos?|dividas?|cotas)\b[^.;]{0,120}?\b(?:por conta|a cargo|de responsabilidade|responsabilidade exclusiva)"
    r" d[oe] (?:arrematante|comprador|adquirente)")
_CLEARED = re.compile(r"\b(?:livres?|desembaracad[oa]s?) (?:e desembaracad[oa]s? )?d[eo]s? (?:todos os )?(?:debitos|dividas)\b"
                      r"[^;]{0,120}?\b(?:art\.?|artigo)\s*(?:130|908)\b")
# "o preço tem o condão de satisfazer o crédito tributário e os demais débitos relativos ao bem (IPTU e Condomínio)"
_FROM_PRICE = re.compile(r"\bpreco tem o condao de satisfazer\b[^.;]{0,120}\bdebitos relativos ao bem\b")
# "o condomínio outorgará, em favor do arrematante, quitação do débito condominial pelo produto do leilão"
_SETTLED_BY_PRICE = re.compile(r"\bquitacao d[oe]s? debitos? [^.;]{0,90}?\bpelo produto d[ao] (?:leilao|arrematacao|venda)\b")
_LATER = re.compile(r"transferencia|apos a|a partir d|posteriores|futur|itbi|imissao")


# "não se sub-rogam no preço", "sem quitação pelo vendedor": the clause says the opposite of a clearance.
NOT_CLEARED = re.compile(
    r"\b(?:nao|nem|sem)\s+(?:(?:se|serao|sera|sao|e|estao|estarao|havera|ha|ocorre|ocorrera|a|fica|ficam|ficara|ficarao)\s+){0,3}"
    r"(?:sub-?\s?rog\w+|livres?\b|desembaracad\w+|quitad\w+|abatid\w+|(?:por conta|de responsabilidade)\s+d[oe]\s+"
    r"(?:vendedor|comitente))|\bsub-?\s?rogacao\b[^,.;]{0,20}\bnao\s+(?:se aplica|ocorr|havera)")
_EXCEPT = re.compile(r"\b(?:excecao|exceto|salvo|com excecao)\b")


def debts(folded: str) -> dict:
    who = {"debt_iptu": set(), "debt_condo": set()}
    for s in sentences(folded):
        tax, condo = bool(_TAX.search(s)), bool(_CONDO.search(s))
        if re.search(r"\b(?:excecao|exceto|salvo|ressalvad\w+)\b[^.;]{0,60}\b130\b", s):
            tax = False
        if NOT_CLEARED.search(s):
            if _REMAINDER.search(s):  # "what the price does not cover": a condition, not a statement
                continue
            value, general = "comprador", False
        elif _SUBROGATED.search(s) and re.search(r"preco|valor|produto|lanco|lance|arremata", s):
            value = "parcial" if _REMAINDER.search(s) else "vendedor"
            # "créditos que recaem sobre o bem, inclusive propter rem" covers taxes and condo fees alike
            general = bool(re.search(r"propter[\s-]*rem|recaem sobre", s))
        elif _SETTLED_BY_PRICE.search(s):
            value, general = "vendedor", False
        elif _BUYER.search(s) and not _LATER.search(s) and not re.search(r"\bnao\b|isent|livre", s):
            value = "parcial" if _REMAINDER.search(s) else "comprador"
            general = False
        elif _CLEARED.search(s) or _FROM_PRICE.search(s):
            value, general = "vendedor", False
        else:
            continue
        # What an exception names is not cleared by the rest of the sentence.
        excepted = _EXCEPT.split(s, maxsplit=1)[1:]
        if excepted and value == "vendedor":
            tax, condo = tax and not _TAX.search(excepted[0]), condo and not _CONDO.search(excepted[0])
            general = False
        if tax or general:
            who["debt_iptu"].add(value)
        if condo:
            who["debt_condo"].add(value)
    out = {}
    for key, values in who.items():
        if "parcial" in values and "comprador" not in values:
            out[key] = "parcial"
        elif len(values) == 1:
            out[key] = values.pop()
    return out


_FIRE = re.compile(r"incendio|funesbom|cbmerj|bombeiro")


def debt_amounts(folded: str) -> dict:
    """IPTU and condominium arrears. The fire-brigade fee is stated beside them and is neither."""
    out = {}
    both = (("debt_iptu_amount", r"iptu", r"condomin"),
            ("debt_condo_amount", r"(?:condomini(?:o|ais|al)|cotas condominiais)", r"iptu"))
    clauses = sentences(folded)
    for key, noun, rival in both:
        values = []
        for s in clauses:
            for m in re.finditer(rf"\b{noun}\b([^$]{{0,110}}?){_MONEY}", s):  # "IPTU ...: R$ 1,00"
                gap, before = m.group(1), s[max(0, m.start() - 60):m.start()]
                if _FIRE.search(gap) or re.search(
                        r"avalia|lance|execuc|venal|iptu|condomin|mensal|cota de r|valor da causa|constam?\b", gap):
                    continue
                if re.search(r"debito|divida|atraso|em aberto", before + gap) or re.search(r":\s*$", gap):
                    values.append(number(m.group(2)))
            for m in re.finditer(  # "R$ 1,00 de débitos de IPTU"
                    rf"{_MONEY}(?:\s*\([^)]{{1,120}}\))?,?\s+(?:de |em |referentes? a |relativos? a[o]? )"
                    rf"(?:debitos?|dividas?)\s+(?:em aberto\s+)?(?:de |do |referentes? a[o]? )?{noun}\b", s):
                values.append(number(m.group(1)))
        value = _only(v for v in values if v >= 1)
        # instalments "a vencer" are stated apart: no single figure is then the debt
        if value and not re.search(rf"\b{noun}\b[^$;]{{0,80}}\ba vencer\b", folded):
            out[key] = value
    return out


_PERCENT = r"(\d{1,2}(?:,\d{1,2})?)\s*%"


def commission(folded: str) -> float | None:
    values = []
    patterns = (rf"\bcomissao\b(?:(?!custas|cartorio|caucao|sinal)[^.;%]){{0,110}}?{_PERCENT}",
                rf"{_PERCENT}\s*(?:\([^)]{{1,30}}\)\s*)?(?:de|a titulo de|referente a)\s+comissao")
    for s in sentences(folded):
        # the fee owed after a settlement or cancellation is not what a buyer pays
        if re.search(r"acordo|remic|remiss|quitac|cancel|suspens|desist", s) and "arremata" not in s:
            continue
        values += [number(m.group(1)) for p in patterns for m in re.finditer(p, s)]
    value = _only(values)
    return value if value and 1 <= value <= 10 else None


# A notice covering many properties states what is possible, not what applies to this one.
_UNSETTLED = re.compile(r"\b(?:caso|se|quando|desde que|conforme|eventual\w*|hipotese|poder[ae]o?|ou nao|rura(?:l|is))\b"
                        r"|contrato|instrumento|escritura|\bav?\s?[-.]\s?\d|\br\s?-\s?\d")
_REFUSES = (r"(?:\b(?:nao (?:e |sera |serao |esta |sao )?(?:permitid\w+|aceit\w+|admitid\w+|admite(?:-se)?|aceita(?:-se)?|"
            r"permite(?:-se)?|aceitamos)|vedad[oa])\b[^.;]{{0,60}}?\b{what}\b"
            r"|\b(?:nao (?:temos|ha(?:vera)?|possui)|sem)(?: (?:a )?(?:possibilidade|utilizacao|uso) d[eo])?(?: o| a)? {what}\b"
            r"|\b{what}\b\s*:\s*nao\b)")
_TAKES = (r"(?:\b(?:aceita|aceito|aceitamos|permite|admite|permitid[oa]|admitid[oa])(?:-se)?\b[^.;]{{0,60}}?\b{what}\b"
          r"|\b{what}\b\s*:\s*sim\b)")


def accepts(folded: str, what: str) -> bool | None:
    values = set()
    for s in sentences(folded):
        if not re.search(rf"\b{what}\b", s) or _UNSETTLED.search(s):
            continue
        if re.search(_REFUSES.format(what=what), s):
            values.add(False)
        elif re.search(_TAKES.format(what=what), s):
            values.add(True)
    return values.pop() if len(values) == 1 else None


def appraisal(folded: str) -> float | None:
    values, updated, totals = [], [], []
    for m in re.finditer(_MONEY, folded):
        before = folded[max(0, m.start() - 200):m.start()]
        words = list(re.finditer(r"\b(?:avaliac\w+|avaliad[oa]s?|avalio|atribuo|atribuid[oa] ao (?:bem|imovel))\b", before))
        if not words:
            continue
        gap = before[words[-1].end():]
        if re.search(r"r\$|venal|debito|iptu|condomin|incendio|execuc|comissao|m2|\bm²|metro|maxim|minim|limitad|ressarc|despesa|parcelamento|causa\b|%", gap):
            # "R$ 100, atualizado R$ 110" restates the same valuation
            if not re.search(r"atualizad[oa][^$]{0,60}$", gap) or re.search(r"debito|iptu|condomin|execuc", gap):
                continue
        value = number(m.group(1))
        if value >= 10_000 and re.search(r"^[^$]{0,20}\btotal\b", gap):
            totals.append(value)  # "avaliação total" adds up several items
        elif value >= 10_000:
            values.append(value)
            if re.search(r"atualizad[oa]", gap):
                updated.append(value)
    return _only(updated) or (_only(values) if values else _only(totals))


_MONTHS = ("janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro",
           "outubro", "novembro", "dezembro")
_DATE = re.compile(rf"\b(\d{{1,2}})(?:[./](\d{{1,2}})[./](20\d\d)|o? de ({'|'.join(_MONTHS)}) de (20\d\d))"
                   r"(?:\D{0,25}?\b(\d{1,2})\s*(?::|h(?:s|oras)?(?![a-z]):?)(\d{2}(?![\d/.]))?)?")


def _iso(m: re.Match) -> str:
    day, month, year, name, year2, hour, minute = m.groups()
    month = int(month) if month else _MONTHS.index(name) + 1
    if not (1 <= month <= 12 and 1 <= int(day) <= 31):
        return ""
    out = f"{year or year2}-{month:02d}-{int(day):02d}"
    if hour and int(hour) < 24:
        out += f" {int(hour):02d}:{minute or '00'}"
    return out


_ROUND = r"(?:{n}\s*\.?\s*[oa]?\.?|{word})\s*(?:publico )?(?:leilao|praca)"
_FIRST = re.compile(r"\b" + _ROUND.format(n="1", word="primeir[oa]"))
_SECOND = re.compile(r"\b" + _ROUND.format(n="2", word="segund[oa]"))


def rounds(folded: str, value: float | None) -> dict:
    out = {}
    pair = re.search(r"\bno dia (" + _DATE.pattern + r").{0,500}?\bavaliac\w+.{0,120}?\bno dia (" + _DATE.pattern + ")", folded)
    if pair:
        first, second = (list(_DATE.finditer(pair.group(i))) for i in (1, 9))
        out["date_1"], out["date_2"] = _iso(first[0]), _iso(second[0])
    else:
        for key, marker, other in (("date_1", _FIRST, _SECOND), ("date_2", _SECOND, _FIRST)):
            found = []
            for m in marker.finditer(folded):
                # "caso nao haja licitante no primeiro leilao, fica designado o dia ..." introduces the second date
                if key == "date_1" and re.search(r"(?:\bnao (?:haja|havendo|houver|sendo)|\bsem licitante)[^.;]{0,60}$",
                                                 folded[max(0, m.start() - 90):m.start()]):
                    continue
                window = folded[m.end():m.end() + 130]
                stops = (other.search(window), re.search(r"\b(?:caso nao|nao havendo|nao houver)\b", window))
                window = window[:min((x.start() for x in stops if x), default=len(window))]
                dates = [d for d in (_iso(x) for x in _DATE.finditer(window)) if d]
                if dates and _DATE.search(window).start() < 70:
                    found.append(dates[1] if len(dates) == 2 and dates[1] > dates[0] else dates[0])
            if date := _only(found):
                out[key] = date
    if out.get("date_1") and out.get("date_2") and out["date_2"] <= out["date_1"]:
        out.pop("date_1"), out.pop("date_2")
    if value and re.search(r"(?:acima d[aoe]s?|igual ou superior a[o]?|a partir d[aoe]|nao inferior a[o]?|pel[oa]s?)\s*(?:valor d[ae]s? )?avaliac", folded):
        out["price_1"] = value
    second = []
    for p in (rf"{_PERCENT}\s*(?:\([^)]{{1,40}}\)\s*)?(?:d[oe]\s+)?(?:valor\s+)?(?:d[aoe]\s+)?(?:ultim[ao]\s+)?(?:avaliac|valor atribuido)",
              ):
        for m in re.finditer(p, folded):
            before = folded[max(0, m.start() - 120):m.start()]
            if re.search(r"sinal|caucao|comissao|entrada|multa|parcel", before[-60:]):
                continue
            second.append(number(m.group(1)))
    percent = _only(second)
    explicit = []
    for m in _SECOND.finditer(folded):
        found = re.match(rf"[^$]{{0,90}}?{_MONEY}", folded[m.end():])
        if found and number(found.group(1)) >= 1000:
            explicit.append(number(found.group(1)))
    # A minimum the notice states beats one worked out from a percentage, which may only be the legal floor.
    if price := _only(explicit):
        out["price_2"] = price
    elif value and percent and 30 <= percent < 100:
        out["price_2"] = round(value * percent / 100, 2)
    return {k: v for k, v in out.items() if v}


_OWN_OFFICE = re.compile(r"leiloeir|endereco (?:fisico|eletronico|comercial)|escritorio|\bvara\b|forum|cartorio|\bsede\b"
                         r"|telefone|bombeiros|funesbom|\bsite\b|e-?mail")


def cep(folded: str, listing: Listing) -> str:
    """The property's postcode: only one written right after this property's own street and number.
    Notices also print the postcodes of the auctioneer, the court and the registry."""
    words, num, _ = anchor(listing)
    if not words:
        return ""
    values = []
    for m in re.finditer(r"\bcep\b\D{0,8}(\d{2}\.?\d{3}-?\d{3})\b", folded):
        before = folded[max(0, m.start() - 160):m.start()]
        street = list(re.finditer(_stem(words[-1]), before))
        if not street:
            continue
        between = before[street[-1].end():]
        if _OWN_OFFICE.search(before[max(0, street[-1].start() - 70):]) or re.search(r"\b(?:rua|avenida|av|estrada|praca)\b", between):
            continue
        if num and not re.search(rf"\b0*{num}\b", re.sub(r"(?<=\d)\.(?=\d{{3}}\b)", "", between)):
            continue
        values.append(re.sub(r"\D", "", m.group(1)))
    value = _only(values)
    return value if value and value.startswith("2") else ""  # RJ CEPs start with 2


_SELLING = re.compile(r"\b(?:leil\w+|leiload\w+|vend\w+|apregoad\w+|arrematac\w+|alienac\w+|penhorad\w+|objeto|bem)\b")
_HISTORY = re.compile(r"\b(?:r|av)\s?[-.]\s?\d{1,3}\b|registrad[oa]|averbad[oa]|doac\w+|heranca|partilha|formal")
_PART = rf"(?:{_PERCENT}|\b(1/2|1/3|1/4|1/5|1/6|1/8|2/3|3/4|metade)(?![\d/]))"
_OF_WHAT = (r"\s*(?:\([^)]{1,30}\)\s*)?(?:d[oae]s?|sobre(?: o| a)?)\s+"
            r"(?:direitos?(?: e ac(?:ao|oes))?(?: aquisitivos)?(?: (?:sobre|ao|do|da)(?: o| a)?)?\s*)?"
            r"(?:imovel|apartamento|casa\b|loja|sala|bem\b|unidade|nua[- ]propriedade|propriedade|direito)")
_FRACTIONS = {"metade": 50.0, "1/2": 50.0, "1/3": 33.33, "1/4": 25.0, "1/5": 20.0, "1/6": 16.67, "1/8": 12.5,
              "2/3": 66.67, "3/4": 75.0}


def share(folded: str) -> float | None:
    """Percent of the property being sold, when the sale itself is of a part."""
    folded = _ABBREVIATION.sub(r"\1 ", folded)
    if m := re.search(legal.SHARE_OF_SEIZED, folded):
        return round(100 / int(m.group(1) or 2), 2)
    values = []
    for m in re.finditer(_PART + _OF_WHAT, folded):
        before = folded[max(0, m.start() - 110):m.start()]
        clause = before[max(before.rfind(". "), before.rfind("; ")) + 1:]
        if not _SELLING.search(clause) or _HISTORY.search(clause):
            continue
        # "50% do valor", "fracao ideal de 1/12 do terreno" and condominium shares are not a sale of a part
        if re.search(r"fracao ideal|caucao|sinal|comissao|meacao|reservad", clause):
            continue
        values.append(number(m.group(1)) if m.group(1) else _FRACTIONS[m.group(2)])
    value = _only(values)
    return value if value and 0 < value < 100 else None


_RIGHTS = re.compile(
    r"\bdireitos?(?: e | e/ou )ac(?:ao|oes)\b|\bdireitos? aquisitivos\b|\bdireitos? d[oa]s? devedora?e?s? fiduci\w+"
    r"|\bdireitos? (?:decorrentes?|oriundos?) d[oe] (?:contrato|promessa|escritura)|\bnua[- ]propriedade\b")


def rights_only(folded: str) -> bool:
    """True when what is auctioned is a right over the property rather than the property."""
    for s in sentences(folded):
        for m in _RIGHTS.finditer(s):
            before = s[max(0, m.start() - 160):m.start()]
            if not (_SELLING.search(before) or re.search(r"\bsobre\b", s[m.end():m.end() + 30])
                    and _SELLING.search(s)):
                continue
            if re.search(r"\b(?:caso|se tratar|quando|hipotese|eventual\w*)\b", before) or _HISTORY.search(before[-70:]):
                continue
            return True
    return False


_COURT = re.compile(r"\bjuizo de direito\b|\bpoder judiciario\b|\bjustica (?:federal|do trabalho)\b"
                    r"|\bvara (?:civel|do trabalho|federal|de familia|de orfaos|empresarial|de fazenda)\b")


def modality(folded: str) -> str:
    """Judicial or extrajudicial, from the notice's heading only. The terms further down mention both
    kinds (debts of a fiduciary sale in a court notice, for instance), so they prove nothing."""
    head = folded[:700]
    if _COURT.search(head) and _CASE.search(folded):
        return "judicial"
    if re.search(r"\bleilao extrajudicial\b|\b9\.?514\b", head) and not _COURT.search(head):
        return "extrajudicial"
    return ""


def from_edital(text: str, listing: Listing) -> dict:
    """Candidate fields for this lot from a notice. Keys are Listing attributes."""
    pages = text.split("\f")
    where = registry_copy.attached([fold(p) for p in pages])
    copied = "\n".join(pages[where[0] - 1:where[1]]) if where else ""
    if where:  # the owners' history in the copy is not the terms of this sale
        text = "\f".join(pages[:where[0] - 1] + pages[where[1]:])
    loose = any(registry_copy.like_sheet(fold(p)) for p in text.split("\f"))
    text = clean(text)
    passage, several = select(text, listing)
    whole = fold(text)
    out = {}
    if passage is None and not several:
        # The Comprei platform serves one notice per sale, naming no lot, from each lot's own page: its terms on
        # debts are the lot's too.
        return debts(whole) if "plataforma comprei" in whole else out
    # Terms of sale apply to every lot in the notice.
    out.update(debts(whole))
    out["restated"] = legal.restated(whole)
    out["commission"] = commission(whole)
    out["modality"] = modality(whole)
    out["financing"] = accepts(whole, "financiamento")
    out["fgts"] = accepts(whole, "fgts")
    if m := next((m for m in _CASE.finditer(text) if not legal.suit_number(text, m.start())), None):
        out["case_number"] = m.group(0)
    if passage is not None:
        t = fold(passage)
        out["registry_acts"] = None if loose else registry_copy.cited(t) or None
        parents = parent_matriculas(whole)
        out["matricula"] = _only(n for n in matriculas_in(t) if n not in parents)
        out["cartorio"] = cartorio(t)
        out.update(areas(t, listing.kind))
        if listing.kind in ("apartamento", "casa", ""):
            out.update(rooms(t))
        elif (n := rooms(t).get("parking")):
            out["parking"] = n
        out.update(facts.read(t, listing.kind, listing.suites or out.get("suites")))
        out["occupancy"] = occupancy(t)
        if listing.address and (numbered := legal.stated_number(listing.address, passage)) != listing.address:
            out["address"] = numbered
        out.update(debt_amounts(t))
        out["cep"] = cep(t, listing)
        out["share"] = share(t)
        flags = (["direitos"] if rights_only(t) else []) + (["fracao"] if out["share"] else [])
        out["flags"] = list(dict.fromkeys(flags + legal.warnings(t if several else whole))) or None
        if out.get("debt_iptu_amount") in legal.foreign_amounts(passage):
            del out["debt_iptu_amount"]
        out["appraisal"] = appraisal(t)
        out.update(rounds(whole, out["appraisal"]))
        if several:  # prices written next to another lot must not leak into this one
            out.pop("price_2", None)
            if price := rounds(t, out["appraisal"]).get("price_2"):
                out["price_2"] = price
        copy = from_matricula(copied, listing) if copied and _mentions(fold(clean(copied)), listing) else {}
        numbers = {n for p in pages[where[0] - 1:where[1]] if (n := registry_number(p))} if copy else set()
        # Copies of two lots in a row look like one: then only the number the notice gives this lot could tell.
        if copy and len(numbers) < 2 and out.get("matricula") in ((copy.get("matricula"),) if several else (None, copy.get("matricula"))):
            out["registry_page"] = where[0]
            for name in ("matricula", "cartorio", "registry_issued"):
                out[name] = out.get(name) or copy.get(name)
    return {k: v for k, v in out.items() if v not in (None, "")}


# ---------------------------------------------------------------- matrícula

_CNM = re.compile(r"\bCNM\s*:?\s*(\d{6})\s*\.\s*(\d)\s*\.\s*(\d{7})\s*-\s*(\d{2})", re.I)


def registry_number(text: str) -> str:
    """The certificate's own matrícula. The national code (CNM) carries a check digit, so OCR errors show."""
    coded = [m.group(3).lstrip("0") for m in _CNM.finditer(text)
             if 98 - int(m.group(1) + m.group(2) + m.group(3)) * 100 % 97 == int(m.group(4))]
    if coded:
        return _only(coded) or ""
    folded = fold(text)
    acts = [m.group(1).replace(".", "").lstrip("0") for m in
            re.finditer(r"\b(?:av|r)\s*[.\-]?\s*\d{1,2}\s*[-/]\s*(?:m\s*[-.]?\s*)?(\d{1,3}\.\d{3}|\d{4,7})\b(?![\-./]\d)", folded)]
    head = matriculas_in(folded[:700]) + [
        m.group(1).replace(".", "") for m in re.finditer(r"\bmatricula\b\D{0,40}?\b(\d{1,3}\.\d{3}|\d{4,7})\b(?![\-/])", folded[:500])]
    if acts:
        best = max(set(acts), key=acts.count)
        if acts.count(best) >= 2 or best in head:
            return best
    return ""


def from_matricula(text: str, listing: Listing) -> dict:
    """Only what identifies and describes the property. The history of owners is never read into fields."""
    value = registry_number(text)
    text = clean(text)
    folded = fold(text)
    if value in parent_matriculas(folded[:1500]):
        value = ""
    words = anchor(listing)[0]
    if words and not any(re.search(_stem(w), folded) for w in words):
        # Another street, or one the OCR lost. The ad's own number on the copy settles which property it is, no more.
        day = registry_copy.issued(folded)
        return {"matricula": value, "registry_issued": day} if day and value and value == listing.matricula.split("-")[0] else {}
    out = {"matricula": value, "cartorio": cartorio(folded[:1500]), "registry_issued": registry_copy.issued(folded), "street_number": house_number(folded, listing)}
    # Of the owners' history only what still binds the property: clauses, a seized part, and rights where no seizure
    # of the property itself stands beside theirs.
    seized = ["direitos"] if re.search(r"\bpenhora\s+(?:em \d\D{0,3}?grau )?(?:sobre os |dos )direitos (?:a compra|aquisitivos)",
                                      folded) and not re.search(r"\bpenhora (?:em \d\D{0,3}?grau )?d[oe] (?:imovel|apartamento)\b",
                                                                folded) else []
    out["flags"] = seized + legal.warnings(folded, registry=True) or None
    # The year may come from an entry made long after the opening one; the rest describes the unit as it opened.
    out.update({k: v for k, v in facts.read(folded, listing.kind).items() if k == "built"})
    start = re.search(r"\bimovel\b\s*[:\-–—.]?", folded)
    if start:
        end = re.search(r"\bproprietari|\btitulo aquisitivo|\bregistro anterior", folded[start.end():])
        description = folded[start.start():start.end() + (end.start() if end else 900)]
        out.update(areas(description, listing.kind))
        found = rooms(description)
        out.update({k: v for k, v in found.items() if k in ("bedrooms", "parking")})
        out.update({k: v for k, v in facts.read(description, listing.kind, listing.suites).items()
                    if k in ("bathrooms", "floor")})
        out["cep"] = cep(description, listing)
    return {k: v for k, v in out.items() if v not in (None, "")}


_HOUSE_NUMBER = r"\b(?:n[o°º.]*\s*)?(\d{1,2}\.?\d{3}|\d{1,5})\b"


def house_number(folded: str, listing: Listing) -> str:
    """The number the document gives the ad's own street, when it gives only one."""
    words = anchor(listing)[0]
    if not words:
        return ""
    found = (m.group(1).replace(".", "") for m in re.finditer(
        rf"{_stem(words[-1])}\w*[\s,.\"”]*{_HOUSE_NUMBER[2:]}", folded))
    return _only(found) or ""


def from_report(text: str, listing: Listing) -> dict:
    """A valuation report: who is there, how big it found the property and its number in the street."""
    folded = fold(clean(text))
    words = anchor(listing)[0]
    if not words or not any(re.search(_stem(w), folded) for w in words):
        return {}
    out = {"occupancy": occupancy(folded), "street_number": house_number(folded, listing)}
    sizes = [number(m.group(1)) for m in re.finditer(r"\bpossui (\d{2,5}(?:,\d+)?) (?:metros quadrados|m2|m²)", folded)]
    if listing.kind in ("apartamento", "casa", "comercial") and not (listing.area_private or listing.area_total):
        out["area_total"] = _only(sizes)
    out.update(facts.read(folded, listing.kind, listing.suites))
    return {k: v for k, v in out.items() if v not in (None, "", "desconhecido")}


# ---------------------------------------------------------------- PDF to text

class Unreadable(Exception):
    pass


def _run(args: list[str], timeout: float) -> str:
    env = {**os.environ, "OMP_THREAD_LIMIT": "1"}
    done = subprocess.run(args, capture_output=True, timeout=timeout, env=env)
    if done.returncode:
        raise Unreadable(f"{args[0]} exit {done.returncode}")
    return done.stdout.decode("utf-8", "replace")


SCAN_AREA = 40  # square inches of pictures on a page; A4 has 97
STAMP_WORDS = 350  # a typed page has more; a scan with only stamps on it has 60 to 230


def needs_ocr(page: str) -> bool:
    words = re.findall(r"[a-z]{1,}", fold(page))
    long = [w for w in words if len(w) >= 3]
    if len(long) < 40:
        return True
    common = sum(w in ("de", "do", "da", "o", "a", "e", "que", "no", "na", "em", "os", "com") for w in words)
    return common < len(words) * 0.04  # a broken font map yields letters but no Portuguese


def text_layer(pdf: Path) -> list[str]:
    info = _run(["pdfinfo", str(pdf)], 30)
    m = re.search(r"^Pages:\s+(\d+)", info, re.M)
    if not m:
        raise Unreadable("no page count")
    count = min(int(m.group(1)), MAX_PAGES)
    pages = _run(["pdftotext", "-layout", "-enc", "UTF-8", "-l", str(count), str(pdf), "-"], 60).split("\f")
    return (pages + [""] * count)[:count]


def scans(pdf: Path) -> set[int]:
    """Pages mostly covered by a picture: a scan, even when a registry's digital stamp gives it some text."""
    try:
        rows = _run(["pdfimages", "-list", "-l", str(MAX_PAGES), str(pdf)], 30).splitlines()[2:]
    except (Unreadable, subprocess.TimeoutExpired, OSError):
        return set()
    covered: dict[int, float] = {}  # square inches: a scan may come in strips
    for c in (row.split() for row in rows):
        if len(c) > 12 and c[2] in ("image", "stencil") and all(v.isdigit() for v in (c[0], c[3], c[4], c[-4], c[-3])):
            x, y = max(int(c[-4]), 1), max(int(c[-3]), 1)
            covered[int(c[0])] = covered.get(int(c[0]), 0) + int(c[3]) / x * int(c[4]) / y
    return {page for page, area in covered.items() if area >= SCAN_AREA}


def ocr_page(pdf: Path, page: int, work: Path) -> str:
    stem = work / f"p{page}"
    try:  # -scale-to bounds the image whatever size the page claims to be
        _run(["pdftoppm", "-f", str(page), "-l", str(page), "-singlefile", "-scale-to", "3300", "-gray", "-png",
              str(pdf), str(stem)], 60)
        return _run(["tesseract", f"{stem}.png", "-", "-l", "por"], 90)
    except (Unreadable, subprocess.TimeoutExpired, OSError) as e:
        log.warning("OCR failed on page %s: %s", page, type(e).__name__)
        return ""
    finally:
        Path(f"{stem}.png").unlink(missing_ok=True)


def ocr_plan(pages: list[str], scanned: set[int] = frozenset()) -> list[int]:
    """Page numbers (from 1) to OCR: all that need it, or the start and the end of a long file."""
    wanted = [i + 1 for i, p in enumerate(pages)
              if needs_ocr(p) or i + 1 in scanned and len(p.split()) < STAMP_WORDS]
    if len(wanted) > MAX_OCR_PAGES_PER_DOC:
        head = MAX_OCR_PAGES_PER_DOC * 2 // 3
        wanted = wanted[:head] + wanted[head - MAX_OCR_PAGES_PER_DOC:]
    return wanted


def have(*tools: str) -> bool:
    return all(shutil.which(t) for t in tools)


class Budget:
    def __init__(self, seconds: float, ocr_pages: int):
        self.deadline, self.pages = time.monotonic() + seconds, ocr_pages

    def expired(self) -> bool:
        return time.monotonic() > self.deadline


class Deferred(Exception):
    """Not read this run (budget or missing tool); try again next time."""


def read_pdf(data: bytes, budget: Budget) -> tuple[str, dict]:
    if len(data) > MAX_BYTES:
        raise Unreadable("file too large")
    if not have("pdftotext", "pdfinfo"):
        raise Deferred("poppler is not installed")
    with tempfile.TemporaryDirectory(prefix="leiloes-doc-") as tmp:
        pdf = Path(tmp) / "doc.pdf"
        pdf.write_bytes(data)
        pages = text_layer(pdf)
        plan = ocr_plan(pages, scans(pdf))
        if plan:
            if not have("tesseract", "pdftoppm"):
                raise Deferred("tesseract is not installed")
            if len(plan) > budget.pages or budget.expired():
                raise Deferred("OCR budget used up")
            budget.pages -= len(plan)
            with ThreadPoolExecutor(max_workers=min(4, os.cpu_count() or 1)) as pool:
                read = list(pool.map(lambda n: ocr_page(pdf, n, Path(tmp)), plan))
            if sum(not t.strip() for t in read) * 2 > len(read):
                raise Unreadable("OCR failed")  # never cache the empty result of a broken OCR
            for page, text in zip(plan, read):
                stamp = pages[page - 1]
                if not needs_ocr(stamp):  # readable as it is: the OCR adds the scan under it
                    pages[page - 1] = f"{text}\n{stamp}"
                elif len(text.strip()) > len(stamp.strip()):
                    pages[page - 1] = text
        if not any(p.strip() for p in pages):
            raise Unreadable("no text")
        return "\f".join(pages), {"pages": len(pages), "ocr_pages": len(plan)}


def html_text(html: str | bytes) -> str:
    soup = BeautifulSoup(html, "html.parser")
    node = soup.select_one(".post-content") or soup.body or soup
    for tag in node(["script", "style", "nav", "header", "footer"]):
        tag.decompose()
    return node.get_text(" ", strip=True)


# ---------------------------------------------------------------- cache and run

def _key(value: str, length: int = 24) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:length]


def _load(path: Path) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":")), encoding="utf-8")
    temp.replace(path)


def get_bytes(client, url: str) -> bytes:
    """The file without leaving a copy on disk. Client.get_bytes caches the raw file, and that cache is
    kept between CI runs, so a notice naming debtors would travel with it."""
    if hasattr(client, "_response"):
        r = client._response(url)
    elif hasattr(client, "_fetch"):
        if not client._allowed(url):
            raise Blocked(f"robots.txt disallows {url}")
        r = client._fetch(url)
        if r.status_code in (401, 403, 429):
            raise Blocked(f"HTTP {r.status_code} at {url}")
        if r.status_code in (404, 410):
            raise Missing(url)
    else:
        return client.get_bytes(url)
    r.raise_for_status()
    return r.content


def fetch(client, url: str, budget: Budget) -> tuple[str, str, dict]:
    """(content hash, text, reading stats)."""
    if urlsplit(url).scheme not in ("http", "https"):
        raise Unreadable("not a web link")
    # Never through client.get: a PDF behind a link without ".pdf" would land in the page cache, names and all.
    data = get_bytes(client, url)
    if not data[:1024].lstrip().startswith(b"%PDF"):
        if urlsplit(url).path.lower().endswith(".pdf") or not data.lstrip().startswith(b"<"):
            raise Unreadable("not a PDF or a web page")
        text = html_text(data)
        return _key("html:" + text, 64), text, {"pages": 0, "ocr_pages": 0}
    text, stats = read_pdf(data, budget)
    return hashlib.sha256(data).hexdigest(), text, stats


_FIELDS = ("area_private", "area_total", "area_land", "bedrooms", "suites", "parking", *facts.NAMES, "matricula", "cartorio",
           "registry_page", "registry_issued", "registry_acts", "case_number", "occupancy", "debt_iptu", "debt_condo", "debt_iptu_amount", "debt_condo_amount",
           "commission", "financing", "fgts", "appraisal", "date_1", "price_1", "date_2", "price_2", "cep", "share", "modality")


def apply(listing: Listing, found: dict, origin: str) -> list[str]:
    """Fill empty fields only; return the names filled."""
    if origin == "matricula" and listing.matricula and found.get("matricula") not in (None, listing.matricula.split("-")[0]):
        return []  # a certificate for another property
    found = dict(found)
    # Round data must agree with what the page already says, or it is another lot or an older notice.
    for n in ("1", "2"):
        date, price = getattr(listing, f"date_{n}"), getattr(listing, f"price_{n}")
        if (date and found.get(f"date_{n}", date)[:10] != date[:10]) or (
                price and abs(found.get(f"price_{n}", price) - price) > price * 0.01):
            for key in ("date_1", "date_2", "price_1", "price_2"):
                found.pop(key, None)
    if listing.direct_sale or listing.sale in ("venda_online", "venda_direta", "licitacao_aberta"):
        for key in ("date_1", "date_2", "price_1", "price_2"):
            found.pop(key, None)
    filled = []
    if (numbered := found.pop("address", "")) and not re.search(r"\d", listing.address):
        listing.address = numbered
        filled.append("address")
    if pair := found.pop("restated", None):
        legal.restate(listing, *pair)
    # "nº 208" in the ad, 1208 in the matrícula or the valuation: the ad lost a digit.
    if true := found.pop("street_number", ""):
        shown = re.search(r"(?<![\d.])(\d{1,4})(?![\d.])", listing.address)
        if shown and len(true) == len(shown[1]) + 1 and true.endswith(shown[1]):
            listing.address = listing.address[:shown.start(1)] + true + listing.address[shown.end(1):]
            filled.append("address")
    for flag in found.get("flags", ()):
        if flag not in listing.flags:
            listing.flags.append(flag)
            filled.append(flag)
    for name in _FIELDS:
        if name not in found:
            continue
        current = getattr(listing, name)
        if name == "registry_issued" and origin == "matricula":
            current = None  # the separate file is the one linked, so its day wins over that of a copy in the notice
        if current not in (None, "") and not (name == "occupancy" and current == "desconhecido"):
            continue
        setattr(listing, name, found[name])
        listing.origin[name] = origin
        filled.append(name)
    return filled


def _priority(listing: Listing) -> int:
    name = fold(listing.neighbourhood)
    return PRIORITY.index(name) if name in PRIORITY else len(PRIORITY)


def enrich(listings: list[Listing], client, cache_dir: Path, *,
           seconds: float | None = None, ocr_pages: int | None = None) -> set[tuple[str, str]]:
    """Fill empty fields of open listings from their edital and matrícula, within the run's budget.

    Returns (document, listing page) for the documents that could not be read this time: what an earlier run
    learned from them still stands.
    """
    cache = Path(cache_dir)
    budget = Budget(seconds if seconds is not None else float(os.getenv("LEILOES_DOC_SECONDS") or DEFAULT_SECONDS),
                    ocr_pages if ocr_pages is not None else int(os.getenv("LEILOES_DOC_OCR_PAGES") or DEFAULT_OCR_PAGES))
    index = _load(cache / "urls.json")
    now = time.time()
    jobs: dict[str, list[tuple[Listing, str]]] = {}
    for listing in listings:
        if listing.closed:
            continue
        for url, origin in ((listing.edital_url, "edital"), (listing.registry_url, "matricula"),
                            (listing.report_url, "laudo")):
            # Caixa's catalogue links thousands of copies, days of reading: only the neighbourhoods that matter most.
            if url and not (listing.source == "Caixa" and _priority(listing) == len(PRIORITY)):
                jobs.setdefault(url, []).append((listing, origin))

    def lot(listing: Listing, origin: str) -> str:
        return _key(f"{origin}|{listing.url}|{listing.address}|{listing.kind}", 16)

    def stored(sha: str) -> dict:
        return _load(cache / "fields" / f"{sha}-v{VERSION}.json")

    results: dict[tuple[int, str], dict] = {}
    pending = []
    for url, wanted in jobs.items():
        entry = index.get(_key(url), {})
        lots = stored(entry["sha"]).get("lots", {}) if entry.get("sha") else {}
        for listing, origin in wanted:
            if (found := lots.get(lot(listing, origin))) is not None:
                results[id(listing), origin] = found
        complete = all(lot(x, o) in lots for x, o in wanted)
        age = now - entry.get("checked", 0)
        if entry.get("error") and age < entry.get("retry_days", RETRY_DAYS) * 86400:
            continue
        if not complete or age > REFRESH_DAYS * 86400:
            # best neighbourhood first; within it, documents never read before stale re-checks
            only_caixa = all(x.source == "Caixa" for x, _ in wanted)  # after everybody else's
            pending.append((only_caixa, min(_priority(x) for x, _ in wanted), complete, entry.get("checked", 0), url))

    read = failed = deferred = used_ocr = 0
    blocked_hosts: set[str] = set()
    for *_, url in sorted(pending):
        host = urlsplit(url).netloc
        if budget.expired() or host in blocked_hosts:
            deferred += 1
            continue
        key, wanted = _key(url), jobs[url]
        try:
            sha, text, stats = fetch(client, url, budget)
            entry = stored(sha) or {"lots": {}}
            for listing, origin in wanted:
                reader = {"matricula": from_matricula, "laudo": from_report}.get(origin, from_edital)
                found = reader(text, listing)
                entry["lots"][lot(listing, origin)] = found
                results[id(listing), origin] = found
            entry.update(stats)
            _save(cache / "fields" / f"{sha}-v{VERSION}.json", entry)
            index[key] = {"sha": sha, "checked": now}
            read += 1
            used_ocr += bool(stats["ocr_pages"])
        except Deferred as e:
            log.info("documents: deferred %s (%s)", url, e)
            deferred += 1
            continue
        except Exception as e:  # one bad document must never break the run
            log.warning("documents: %s: %s", url, type(e).__name__)
            days = RETRY_DAYS
            if isinstance(e, Blocked):
                days = REFRESH_DAYS
                if "robots" not in str(e):
                    blocked_hosts.add(host)
            elif isinstance(e, (Missing, Unreadable)):
                days = REFRESH_DAYS
            index[key] = {**index.get(key, {}), "checked": now, "error": type(e).__name__, "retry_days": days,
                          # a document that is gone, or that the site disallows, keeps nothing it once said
                          "gone": isinstance(e, Missing) or isinstance(e, Blocked) and "robots" in str(e)}
            failed += 1
        _save(cache / "urls.json", index)

    filled: dict[str, int] = {}
    for listing in listings:
        for origin in ("edital", "matricula", "laudo"):  # the notice describes the sale, so it goes first
            if (found := results.get((id(listing), origin))) is not None:
                for name in apply(listing, found, origin):
                    filled[name] = filled.get(name, 0) + 1
    # A warning, so that the run's log shows it: a document left for later is why a value can be missing.
    log.warning("documents: %d linked, %d read (%d with OCR), %d failed, %d left for later; filled %s",
                len(jobs), read, used_ocr, failed, deferred, dict(sorted(filled.items())))
    return {(url, x.url) for url, wanted in jobs.items() if not index.get(_key(url), {}).get("gone")
            for x, origin in wanted if (id(x), origin) not in results}
