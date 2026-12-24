"""Wording as found in real ads, notices and valuations. Names and case numbers are left out."""
import pytest

from screener import facts
from screener.documents import fold


@pytest.mark.parametrize("text,suites,expected", [
    ("composto de 4 quartos, 3 banheiros, cozinha", None, 3),
    ("Quartos: 4. Banheiros: 2. Sala / Cozinha: Sim.", None, 2),
    ("2 quartos, sendo 1 suíte, sala, cozinha, 1 banheiro social", 1, 2),  # the suite has its own
    ("3 quartos (1 suíte), 2 banheiros", 1, 2),
    ("uma suíte, dois quartos, um banheiro", 1, None),  # is the suite's counted? unclear
    ("3 quartos, sendo um deles suíte, 2 banheiros", None, None),  # a suite nobody counted
    ("2 quartos, WC, SL, COZINHA", None, 1),
    ("2 quartos, A.SERV, 2 WCS, SL, COZINHA", None, 2),
    ("3 quartos, 3 WCS, WC EMP, 2 SLS", None, 3),
    ("2 qto(s), WC, 1 sala(s), cozinha", None, None),  # Caixa's list writes WC however many there are
    ("sala, dois quartos, banheiro e cozinha", None, None),
    ("um quarto e um banheiro de empregada", None, None),
    ("no 1º pavimento, 2 banheiros e sala; no 2º pavimento, 1 banheiro e 3 quartos", None, None),
    ("no 1º pavimento, um banheiro e sala; no 2º pavimento, um banheiro e 3 quartos", None, None),
    ("3 quartos, 3 banheiros. O imóvel é composto por três quartos, 3 banheiros, sala", None, 3),
])
def test_bathrooms(text, suites, expected):
    assert facts.bathrooms(fold(text), suites) == expected


@pytest.mark.parametrize("text,expected", [
    ("Apartamento 304, localizado no 3º andar, com direito a vaga", "3º andar"),
    ("Apartamento 301, do Edifício situado na Rua Vasco Alves, localizado no 4º pavimento", "4º pavimento"),
    ("Ano de Construção: 1970. Andar: 11º pavimento.", "11º pavimento"),
    ("Pavimento: Térreo, Vaga de Garagem: Não possui", "térreo"),
    ("Apartamento 10º Andar - 3 Quartos", "10º andar"),
    ("apartamento nº 302, tipo C, do bloco 27, situado no 3º pavimento do prédio", "3º pavimento"),
    ("a vaga de garagem do apartamento está localizada no 1º pavimento garagem elevada", ""),
    ("apartamento 101 com vaga situada no 2º pavimento", ""),
    ("prédio com 12 pavimentos, 4 apartamentos por andar", ""),
    ("pesquisas em sites como: imóvel on, quinto andar, imóvel web", ""),
    ("15ª Vara Cível, Av. Erasmo Braga, 115, 3º andar, sala 211", ""),
    ("tipo cobertura, sendo o primeiro andar, uma sala, e no segundo andar, um quarto", ""),
])
def test_floor(text, expected):
    assert facts.floor(fold(text)) == expected


@pytest.mark.parametrize("text,expected", [
    ("O edifício, construído em 1970, apresenta padrão médio", 1970),
    ("Ano de construção do edifício: 2004.", 2004),
    ("foi construído no ano de 1972, segundo os dados da Prefeitura", 1972),
    ("Construção datada de 2006, prédio no alinhamento", 2006),
    ("PRÉDIO: Construção em padrão antigo, datado de 1985, na via pública", 1985),
    ("cuja construção data de 1960", 1960),
    ("tipologia apartamento, idade 1980, inscrição imobiliária", 1980),
    ("Idade: 69 anos (1953). Preço do m²", 1953),
    ("com duas vagas de garagem, em prédio construído em 2018", 2018),
    ('tendo sido o "habite-se" concedido em 21/06/05', 2005),
    ("Habite-se de 10.10.95 (Av.08, de 07/11/1995)", 1995),
    ("construído em 1972. CONSTRUÇÃO: Habite-se concedido em 29/08/1973", 1972),  # said outright beats the permit
    ("com o habite-se 1ª via nº 0027/99, processo nº 12024/98, de 08/12/98", 1999),  # not the date of the case
    ("Nos termos da certidão do “habite-se” nº 161/18, expedida pela Secretaria", 2018),
    ("CONSTRUÇÃO/HABITE-SE: Protocolo: 703415 de 13/12/2024", None),
    ("importará na não concessão de habite-se para qualquer edificação. Rio, 17 de abril de 2013", None),
    ("edifício construído na década de 1950", None),
    ("construído em 1972; o bloco 2 foi construído em 1981", None),
    ("prédio reformado em 2015", None),
    ("amostra comparativa: apartamento construído em 2010", None),
    ("área construída de 1980 m²", None),
    ("AV-2 CONSTRUÇÃO: averbada em 21/05/1953", None),  # when it was written down, not built
])
def test_built(text, expected):
    assert facts.built(fold(text)) == expected


@pytest.mark.parametrize("text,expected", [
    ("com idade aparente de quarenta anos e regular estado", 40),
    ("Idade aparente: 25 anos", 25),
    ("idade estimada de aproximadamente trinta e cinco anos", 35),
    ("proprietário com idade de 60 anos", None),
    ("idade aparente compatível com a real", None),
])
def test_apparent_age(text, expected):
    assert facts.apparent_age(fold(text)) == expected


@pytest.mark.parametrize("text,fee,tax", [
    ("Valor do condomínio (mês): R$ 2.145 Valor do IPTU (ano): R$ 3.796 A. DESOCUPADO", 2145, 3796),
    ("Custos mensais IPTU 2026: R$ 1.570,92 (Em pagamento parcelado - Em Dia) Condomínio: R$ 680,00/mês", 680, 1570.92),
    ("Valor aproximado do IPTU anual: R$ 199,13.", None, 199.13),
    ("cota condominial mensal de R$ 1.250,00", 1250, None),
    ("Débitos do Imóvel: IPTU (inscrição nº 1): R$ 9.131,15, referente aos exercícios de 2020 a 2026", None, None),
    ("a unidade apresenta débitos de Condomínio no valor total de R$ 50.377,21", None, None),
    ("Débito de condomínio: R$ 900,00 mensais em atraso", None, None),
    ("IPTU R$ 385,00", None, None),  # a month's or a year's?
])
def test_running_costs(text, fee, tax):
    assert (facts.condo_fee(fold(text)), facts.iptu(fold(text))) == (fee, tax)


def test_only_what_the_kind_can_have():
    text = fold("Andar: 3. Ano de construção: 1990. 2 banheiros")
    assert facts.read(text, "apartamento") == {"bathrooms": 2, "floor": "3º andar", "built": 1990}
    assert facts.read(text, "casa") == {"bathrooms": 2, "built": 1990}
    assert facts.read(text, "terreno") == {}


def test_a_waived_property_tax_is_not_a_cost():
    assert facts.iptu(fold("Custos mensais IPTU 2026: R$ 188,55 (isento)")) is None
    assert facts.iptu(fold("Custos mensais IPTU 2026: R$ 1.570,92 (isento)")) is None
    assert facts.iptu(fold("Custos mensais IPTU 2026: R$ 1.570,92")) == 1570.92
