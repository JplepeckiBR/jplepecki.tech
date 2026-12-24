"""Extraction errors found by the pre-launch review; the snippets are invented in the same shapes."""
import pytest

from screener import fields, geo
from screener.models import Listing
from screener.scrapers.common import finish, street_address


def listing(kind="apartamento", **kw):
    return Listing(source="s", url="u", title=kw.pop("title", "Lote"), kind=kind, **kw)


@pytest.mark.parametrize("kind,text,expected", [
    ("comercial", "Trata-se da sala comercial no 606, situada na Rua Exemplo", "Sala 606"),
    ("comercial", "Uma sala comercial de nº: 1220 localizada na Av. Exemplo", "Sala 1220"),
    ("apartamento", "“Apartamento nº 205, do edifício", "Apto 205"),
    ("apartamento", "Rua Exemplo, s/n, Apartamento nº 107, Bloco 04, do condomínio", "Apto 107, Bloco 04"),
    ("casa", "Casa 10, com frente para a Rua Interna 3", "Casa 10"),
    ("apartamento", "Rua Exemplo, nº. 1.001, Bloco 01 – Apto 1.007", "Apto 1007, Bloco 01"),
    ("comercial", "O leilão será no escritório do leiloeiro, sala 303. Loja em Exemplo", ""),
    ("apartamento", "apartamento com 2 quartos", ""),
])
def test_unit(kind, text, expected):
    assert fields.unit("", kind, text) == expected


def test_parking_of_the_whole_building_is_not_the_flats():
    assert fields.parking("das 84 vagas que o Empreendimento possui 13 são cobertas") is None
    assert fields.fill(listing(), "condomínio com 84 vagas").parking is None
    assert fields.parking("apartamento com 2 vagas de garagem") == 2


def test_rights_of_a_fiduciary_debtor_are_flagged():
    assert "direitos" in fields.flags("os “Direitos do devedor fiduciário decorrentes do contrato”")
    assert "direitos" not in fields.flags("direitos do credor fiduciário preservados")


@pytest.mark.parametrize("text,share", [
    ("DIREITO E AÇÃO DE 1/3 SOBRE LOJA", 33.33),
    ("correspondente a um terço do imóvel", 33.33),
    ("50% dos direitos aquisitivos da executada", 50),
    ("fração ideal de 1/4 do lote", None),
    ("fração de 1/680 do terreno", None),
])
def test_share(text, share):
    assert fields.share(text) == share


def test_one_plot_number_is_not_the_area():
    text = "Terreno. Não é possível identificar o nº 20 que, conforme consta no IPTU, tem 61 metros quadrados."
    assert fields.fill(listing("terreno"), text).area_land is None


@pytest.mark.parametrize("text,number", [
    ("Matrícula nº: 47.112 A descrição", "47112"),
    ("sob a matrícula nº 3246-2F, consta", "3246"),
    ("descrito nas Matrículas 101352 ,101285 e 101351", "101352"),
])
def test_matricula(text, number):
    assert fields.matricula(text) == number


@pytest.mark.parametrize("raw,expected", [
    ("CAEX Nº 103 - EMPRESA EXEMPLO EPP - Lote 01, do PAL 1.000, da Avenida Brasil", "Avenida Brasil"),
    ("Imóvel situado na Rua Exemplo, 88, Cidade Nova, Rio de Janeiro. Trata-se de um terreno", "Rua Exemplo, 88, Cidade Nova, Rio de Janeiro"),
    ("Direito e Ação sobre o Apartamento 302, situado na Rua Exemplo, 140, Algodoal, Cabo Frio/RJ. Com direito a duas",
     "Rua Exemplo, 140, Algodoal, Cabo Frio/RJ"),
    ("Rua Dr. Exemplo, nº 10, Bloco 1", "Rua Dr. Exemplo, nº 10, Bloco 1"),
    ("Apartamento em Três Rios/RJ", ""),
    ("Estrada que dá saída aos bairros", ""),
])
def test_street_address(raw, expected):
    assert street_address(raw) == expected


def test_headline_gives_way_to_the_street_in_the_description():
    x = listing(address="Apartamento em Três Rios/RJ", city="Três Rios")
    finish(x, "Apartamento nº 301, bloco 03, situado na Av. Exemplo esquina da rua Outra, no bairro Vila Isabel")
    assert (x.address, x.complement, x.neighbourhood) == ("Av. Exemplo", "Apto 301, Bloco 03", "Vila Isabel")


@pytest.mark.parametrize("city,address,text,expected", [
    ("Niterói", "Travessa Exemplo, 208, Engenhoca, Niterói, RJ", "", "Engenhoca"),
    ("Nova Iguaçu", "Rua Exemplo, 35", "LOTE 35 – BAIRRO BANDEIRANTES – CASA", "Bandeirantes"),
    ("São Gonçalo", "Rua Exemplo, 1", "O bairro Alcântara onde está localizado", "Alcântara"),
    ("Niterói", "Rua Exemplo, 1, Niterói, RJ", "atual denominação do Bairro – se entender", ""),
    (geo.RIO, "Rua Exemplo, 1", "no bairro Central de Negócios", ""),
])
def test_district(city, address, text, expected):
    assert geo.district(city, address, text) == expected


@pytest.mark.parametrize("text,share", [
    ("Apartamento Exemplo. (R-14) – Cessão: fica registrada a Cessão de Direitos à aquisição de metade do imóvel", None),
    ("Consta no R.17, a penhora da parte ideal de 50% da nua-propriedade do imóvel", None),
    ("Apartamento n° 302, (leilao de 25% da nua-propriedade) pertencente à executada. Consta no R.15, o arrolamento "
     "da parte ideal de 50% do imóvel", 25),
    ("Será vendida em leilão a metade do imóvel", 50),
    ("Direito e Ação correspondente a 1/3 dos direitos aquisitivos", 33.33),
    ("Apartamento 101. O antigo dono deixou 50% do imóvel aos filhos.", None),
])
def test_share_only_from_wording_about_the_sale(text, share):
    x = fields.fill(listing(), text)
    assert x.share == share and ("fracao" in x.flags) == bool(share)


@pytest.mark.parametrize("raw", [
    "Rua do Cajueiro, 301, Exemplo", "Estrada dos Três Rios, 2355", "Avenida dos Exemplos, 10 - Centro",
    "BR 493, no condomínio", "Estrada da Paciência, 615",
])
def test_street_with_a_connector(raw):
    assert street_address(raw)


def test_a_lone_letter_after_apartment_is_not_a_unit():
    assert fields.complement("APARTAMENTO C/ 01 VAGA") == ""
    assert fields.complement("apartamento A venda") == ""
    assert fields.complement("Apartamento A, Bloco B") == "Apto A, Bloco B"


def test_beach_avenues_and_streets_named_after_a_married_name():
    assert street_address("Praia de Botafogo, 384 - Rio de Janeiro/RJ")
    assert street_address("Estrada Doutor Plínio Casado, 2450")
    assert street_address("Casa na Praia do Anil") == ""


def test_unit_far_down_a_notice_needs_its_number_mark():
    head = "EDITAL. " + "Texto do juízo. " * 60
    assert fields.unit("", "apartamento", head + "descrito: Apartamento nº 205, do edifício") == "Apto 205"
    assert fields.unit("", "apartamento", head + "apartamento 3 vezes") == ""
