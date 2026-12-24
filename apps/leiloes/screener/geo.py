"""Which city and neighbourhood of Rio de Janeiro state a listing is in."""
import re

from . import text

RIO = "Rio de Janeiro"

# The city's neighbourhoods.
BAIRROS = """Abolição|Acari|Água Santa|Alto da Boa Vista|Anchieta|Andaraí|Anil|Bancários|Bangu|Barra da Tijuca|
Barra de Guaratiba|Barra Olímpica|Barros Filho|Benfica|Bento Ribeiro|Bonsucesso|Botafogo|Brás de Pina|Cachambi|
Cacuia|Caju|Camorim|Campinho|Campo dos Afonsos|Campo Grande|Cascadura|Catete|Catumbi|Cavalcanti|Centro|
Cidade de Deus|Cidade Nova|Cidade Universitária|Cocotá|Coelho Neto|Colégio|Complexo do Alemão|Copacabana|
Cordovil|Cosme Velho|Cosmos|Costa Barros|Curicica|Del Castilho|Deodoro|Encantado|Engenheiro Leal|
Engenho da Rainha|Engenho de Dentro|Engenho Novo|Estácio|Flamengo|Freguesia|Galeão|Gamboa|Gardênia Azul|Gávea|
Gericinó|Glória|Grajaú|Grumari|Guadalupe|Guaratiba|Higienópolis|Honório Gurgel|Humaitá|Inhaúma|Inhoaíba|Ipanema|
Irajá|Itanhangá|Jacaré|Jacarepaguá|Jacarezinho|Jardim América|Jardim Botânico|Jardim Carioca|Jardim Guanabara|
Jardim Sulacap|Joá|Lagoa|Laranjeiras|Leblon|Leme|Lins de Vasconcelos|Madureira|Magalhães Bastos|Mangueira|
Manguinhos|Maracanã|Maré|Marechal Hermes|Maria da Graça|Méier|Moneró|Olaria|Oswaldo Cruz|Paciência|
Padre Miguel|Paquetá|Parada de Lucas|Parque Anchieta|Parque Colúmbia|Pavuna|Pechincha|Pedra de Guaratiba|Penha|
Penha Circular|Piedade|Pilares|Pitangueiras|Portuguesa|Praça da Bandeira|Praça Seca|Praia da Bandeira|
Quintino Bocaiúva|Ramos|Realengo|Recreio dos Bandeirantes|Riachuelo|Ribeira|Ricardo de Albuquerque|Rio Comprido|
Rocha|Rocha Miranda|Rocinha|Sampaio|Santa Cruz|Santa Teresa|Santíssimo|Santo Cristo|São Conrado|
São Cristóvão|São Francisco Xavier|Saúde|Senador Camará|Senador Vasconcelos|Sepetiba|Tanque|Taquara|Tauá|
Tijuca|Todos os Santos|Tomás Coelho|Turiaçu|Urca|Vargem Grande|Vargem Pequena|Vasco da Gama|Vaz Lobo|
Vicente de Carvalho|Vidigal|Vigário Geral|Vila da Penha|Vila Isabel|Vila Kosmos|Vila Militar|Vila Valqueire|
Vista Alegre|Zumbi"""

# The state's 92 municipalities.
CIDADES = """Angra dos Reis|Aperibé|Araruama|Areal|Armação dos Búzios|Arraial do Cabo|Barra do Piraí|Barra Mansa|
Belford Roxo|Bom Jardim|Bom Jesus do Itabapoana|Cabo Frio|Cachoeiras de Macacu|Cambuci|Campos dos Goytacazes|
Cantagalo|Carapebus|Cardoso Moreira|Carmo|Casimiro de Abreu|Comendador Levy Gasparian|Conceição de Macabu|
Cordeiro|Duas Barras|Duque de Caxias|Engenheiro Paulo de Frontin|Guapimirim|Iguaba Grande|Itaboraí|Itaguaí|
Italva|Itaocara|Itaperuna|Itatiaia|Japeri|Laje do Muriaé|Macaé|Macuco|Magé|Mangaratiba|Maricá|Mendes|Mesquita|
Miguel Pereira|Miracema|Natividade|Nilópolis|Niterói|Nova Friburgo|Nova Iguaçu|Paracambi|Paraíba do Sul|Paraty|
Paty do Alferes|Petrópolis|Pinheiral|Piraí|Porciúncula|Porto Real|Quatis|Queimados|Quissamã|Resende|Rio Bonito|
Rio Claro|Rio das Flores|Rio das Ostras|Santa Maria Madalena|Santo Antônio de Pádua|São Fidélis|
São Francisco de Itabapoana|São Gonçalo|São João da Barra|São João de Meriti|São José de Ubá|
São José do Vale do Rio Preto|São Pedro da Aldeia|São Sebastião do Alto|Sapucaia|Saquarema|Seropédica|
Silva Jardim|Sumidouro|Tanguá|Teresópolis|Trajano de Moraes|Três Rios|Valença|Varre-Sai|Vassouras|
Volta Redonda"""


def _table(block: str) -> dict[str, str]:
    return {text.norm(n): n for n in (p.strip() for p in block.split("|"))}


_BAIRROS = _table(BAIRROS) | {"recreio": "Recreio dos Bandeirantes"}
_CIDADES = _table(CIDADES) | {"buzios": "Armação dos Búzios", "sao pedro d aldeia": "São Pedro da Aldeia", "parati": "Paraty", "trajano de morais": "Trajano de Moraes"}


def _pattern(table: dict) -> re.Pattern:
    # Longest first, so "Barra da Tijuca" is not read as "Tijuca".
    return re.compile(r"\b(" + "|".join(re.escape(k) for k in sorted(table, key=len, reverse=True)) + r")\b")


CITIES = frozenset(_CIDADES.values()) | {RIO}
_BAIRRO_RE, _CIDADE_RE = _pattern(_BAIRROS), _pattern(_CIDADES)
# A street name often contains a place name ("Rua Barão de Ipanema"): drop it up to the next separator.
_STREET = re.compile(r"\b(rua|r\.|avenida|av\b\.?|estrada|estr\.|est\.|travessa|praca|alameda|rodovia)\s+[^,;()/–-]*")
_OTHER_STATE = re.compile(r"(?:/|\s-\s|,\s*|\()(AC|AL|AM|AP|BA|CE|DF|ES|GO|MA|MG|MS|MT|PA|PB|PE|PI|PR|RN|RO|RR|RS|SC|SE|SP|TO)\b")


def outside_state(*texts: str) -> bool:
    joined = " ".join(t[:300] for t in texts if t)
    return bool(_OTHER_STATE.search(joined)) and not re.search(r"(?:/|-|,)\s*RJ\b", joined)


# "Freguesia de Jacarepaguá" (or "de Campo Grande", "de Irajá") is the old parish of the registry, not the
# Freguesia neighbourhood, unless the text says "bairro Freguesia".
_PARISH = re.compile(r"(?<!bairro )(?<!bairro da )(?<!bairro de )\bfreguesia d[eoa]s? (?:jacarepagu[áa]|campo grande|"
                     r"iraj[áa]|inha[úu]ma|santa cruz|guaratiba|engenho \w+|s[ãa]o \w+|nossa senhora[ \w]*)", re.I)
# "Centro Esportivo" or "Centro Comercial" is a building, not the Centro neighbourhood.
_NOT_CENTRO = re.compile(r"\bcentro (?:esportivo|comercial|empresarial|m[ée]dico|educacional|cultural|universit[áa]rio|"
                         r"administrativo|log[íi]stico)", re.I)


_STATE_MARK = re.compile(r"(?:\s*[/,–-]\s*rj|\s*\(rj\))$")


def canonical_city(name: str) -> str:
    """One of the state's 92 municipalities, or ""; a Rio neighbourhood given as a city is in Rio."""
    n = _STATE_MARK.sub("", text.norm(name))  # "Niterói (RJ)"; another state's marker is left, and matches nothing
    if n == "rio de janeiro" or (n not in _CIDADES and n in _BAIRROS):
        return RIO
    return _CIDADES.get(n, "")


def canonical_bairro(name: str) -> str:
    n = text.norm(re.sub(r"\s*\(.*?\)", "", name))
    if _PARISH.fullmatch(n):
        return ""
    return _BAIRROS.get(n) or re.sub(r" (D[aeo]s?|E) ", lambda m: m.group(0).lower(), name.strip().title())


def locate(address: str, title: str = "", description: str = "") -> tuple[str, str]:
    """(city, neighbourhood); either may be "" when the ad does not say."""
    parts = [_NOT_CENTRO.sub(" ", _PARISH.sub(" ", p)) for p in (address, title, description[:600])]
    stripped = [_STREET.sub(" ", re.sub(r"[`'´’]", " ", text.norm(p))) for p in parts]
    # "Casa em Areal - Araruama/RJ": a district may share a town's name, so the last one named wins.
    city = next((_CIDADES[found[-1]] for t in stripped if (found := _CIDADE_RE.findall(t))), "")
    if city:
        return city, ""
    target = text.neighbourhood(*parts)
    # "Estrada da Gávea, 681, São Conrado": a name found only inside a street's yields to one stated apart from it.
    if target and not any(re.search(rf"\b{text.norm(target)}\b", t) for t in stripped):
        if stated := next((m for t in stripped if (m := _BAIRRO_RE.search(t))), None):
            return RIO, _BAIRROS[stated.group(1)]
    if target:
        return RIO, target
    for t in stripped:
        if m := _BAIRRO_RE.search(t):
            return RIO, _BAIRROS[m.group(1)]
    return (RIO if any("rio de janeiro" in t for t in stripped) else ""), ""


_NAME = r"[A-ZÀ-Ü][\wÀ-ü']+(?:\s+(?:(?:d[aeo]s?|e)\s+)?[A-ZÀ-Ü0-9][\wÀ-ü']*){0,4}"
_NOT_A_DISTRICT = re.compile(r"^(rua|av|avenida|estrada|travessa|rodovia|alameda|praca|lote|quadra|casa|apto|"
                             r"apartamento|bloco|sala|loja|condominio|edificio|residencial|terreno|predio|imovel|km|"
                             r"cidade d[eo]|municipio|nesta|onde|zona|rj|s/?n)\b|\d")


def district(city: str, address: str, *texts: str) -> str:
    """The neighbourhood a listing states: before the city in its address, or after "bairro"."""
    candidates = []
    segments = [s.strip() for s in re.split(r",|\s[–-]\s", address)]
    for i, segment in enumerate(segments[1:], 1):
        if text.norm(re.sub(r"\s*/\s*RJ\b.*$", "", segment, flags=re.I)) == text.norm(city):
            candidates.append(segments[i - 1])
    for t in (address, *texts):
        candidates += re.findall(rf"\b(?i:bairro)\s*:?\s+(?:(?i:d[eoa]s?)\s+)?({_NAME})", t)
    for name in candidates:
        n = text.norm(name)
        if city == RIO:
            if n in _BAIRROS:
                return _BAIRROS[n]
        elif re.fullmatch(_NAME, name) and n != text.norm(city) and not _NOT_A_DISTRICT.search(n):
            return canonical_bairro(name)
    return ""
