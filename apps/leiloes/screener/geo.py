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


_BAIRROS = _table(BAIRROS) | {"recreio": "Recreio dos Bandeirantes", "freguesia de jacarepagua": "Freguesia"}
_CIDADES = _table(CIDADES) | {"buzios": "Armação dos Búzios", "sao pedro d aldeia": "São Pedro da Aldeia", "parati": "Paraty"}


def _pattern(table: dict) -> re.Pattern:
    # Longest first, so "Barra da Tijuca" is not read as "Tijuca".
    return re.compile(r"\b(" + "|".join(re.escape(k) for k in sorted(table, key=len, reverse=True)) + r")\b")


_BAIRRO_RE, _CIDADE_RE = _pattern(_BAIRROS), _pattern(_CIDADES)
# A street name often contains a place name ("Rua Barão de Ipanema"): drop it up to the next separator.
_STREET = re.compile(r"\b(rua|r\.|avenida|av\b\.?|estrada|estr\.|travessa|praca|alameda|rodovia)\s+[^,;()/–-]*")
_OTHER_STATE = re.compile(r"(?:/|\s-\s|,\s*)(AC|AL|AM|AP|BA|CE|DF|ES|GO|MA|MG|MS|MT|PA|PB|PE|PI|PR|RN|RO|RR|RS|SC|SE|SP|TO)\b")


def outside_state(*texts: str) -> bool:
    joined = " ".join(t[:300] for t in texts if t)
    return bool(_OTHER_STATE.search(joined)) and not re.search(r"(?:/|-|,)\s*RJ\b", joined)


def canonical_city(name: str) -> str:
    n = text.norm(name)
    return RIO if n == "rio de janeiro" else _CIDADES.get(n, name.strip().title())


def canonical_bairro(name: str) -> str:
    n = text.norm(re.sub(r"\s*\(.*?\)", "", name))
    return _BAIRROS.get(n, name.strip().title())


def locate(address: str, title: str = "", description: str = "") -> tuple[str, str]:
    """(city, neighbourhood); either may be "" when the ad does not say."""
    parts = [address, title, description[:600]]
    stripped = [_STREET.sub(" ", re.sub(r"[`'´’]", " ", text.norm(p))) for p in parts]
    city = next((_CIDADES[m.group(1)] for t in stripped if (m := _CIDADE_RE.search(t))), "")
    if city:
        return city, ""
    target = text.neighbourhood(*parts)
    if target:
        return RIO, target
    for t in stripped:
        if m := _BAIRRO_RE.search(t):
            return RIO, _BAIRROS[m.group(1)]
    return (RIO if any("rio de janeiro" in t for t in stripped) else ""), ""
