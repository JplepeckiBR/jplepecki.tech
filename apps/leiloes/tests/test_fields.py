"""Snippets follow real ad wording. Names and registry numbers are invented."""
import pytest

from screener import documents, fields, geo, text
from screener.models import Listing


def filled(body, title="", **kw):
    x = Listing("s", "u", title, **kw)
    return fields.fill(x, title, body)


@pytest.mark.parametrize("body,expected", [
    ("Área construída privativa de 44,73m²; Área construída de uso comum de 9,26579m²; "
     "Área construída total de 53,9957m².", (44.73, 54.0, None)),
    ("Área privativa de 46,000m²; Área comum (inclui garagem) de 45,473m² (31,099m² coberta).", (46.0, None, None)),
    ("Terreno com área total de 62.920m2, localizado na rodovia.", (None, None, 62920)),
    ("Área do terreno: 400,00m²; Área construída: 246,60m². Matr. 26.151 do 2º CRI Local.", (None, 246.6, 400)),
    ("379m² de área construída e 297m² de área de terreno.", (None, 379, 297)),
    ("Apartamento 79 m² (privativa + comum) com 01 vaga", (None, 79, None)),
    ("imóvel de 1938, com 740m² de área edificada", (None, 740, None)),
    ("casa com área útil de 120,5 metros quadrados", (120.5, None, None)),
    ("Valor de avaliação R$ 2.181,97/m². Piscina = 19,90m²", (None, None, None)),
])
def test_areas(body, expected):
    x = filled(body)
    assert (x.area_private, x.area_total, x.area_land) == expected


def test_hectares_and_unlabelled_area_of_land():
    assert filled("Sítio com 2,5 hectares", kind="rural").area_land == 25000
    assert filled("Lote 308 m2", kind="terreno").area_land == 308


def test_several_properties_in_one_notice_leave_area_empty():
    x = filled("Lote 1: área construída de 50m². Lote 2: área construída de 120m². Lote 3: área construída de 300m².")
    assert x.area_total is None


@pytest.mark.parametrize("body,expected", [
    ("composto por sala, 2 quartos, sendo uma suíte, banheiro", (2, 1)),
    ("5 quartos, sendo 2 suítes", (5, 2)),
    ("uma suíte, dois quartos, um banheiro", (3, 1)),
    ("apartamento com três quartos e quarto de empregada", (3, None)),
    ("sala e quarto, cozinha", (1, None)),
    ("2 quartos de empregada", (None, None)),
    ("o segundo quarto tem piso de taco", (None, None)),
])
def test_rooms(body, expected):
    assert fields.rooms(body) == expected


@pytest.mark.parametrize("body,expected", [
    ("Direito a 03 (três) vagas na garagem", 3),
    ("Apartamento com direito a vaga de garagem", 1),
    ("com uma vaga de garagem de nº 32", 1),
    ("o apartamento 704 não tem vaga de garagem", None),
    ("área comum inclui vaga", None),
])
def test_parking(body, expected):
    assert fields.parking(body) == expected


@pytest.mark.parametrize("body,share,flag", [
    ("Leilão de 50% do imóvel situado na Rua X", 50, "fracao"),
    ("1/2 (metade) do Lote de terreno", 50, "fracao"),
    ("25% (vinte e cinco por cento) do apartamento 101", 25, "fracao"),
    ("Direito e ação sobre o apartamento 201", None, "direitos"),
    ("a partir de 50% do valor da avaliação do imóvel", None, None),
    ("fração ideal de 26,8777% do terreno", None, None),
    ("Apartamento com direito a uma vaga", None, None),
])
def test_share_and_flags(body, share, flag):
    x = filled(body)
    assert x.share == share
    assert x.flags == ([flag] if flag else [])


@pytest.mark.parametrize("body,expected", [
    ("A comissão do leiloeiro, correspondente a 5% (cinco por cento), será paga pelo arrematante", 5),
    ("acrescida de 5% de comissão ao Leiloeiro no ato da arrematação", 5),
    ("comissão do leiloeiro em 2,5% sobre o valor da avaliação", 2.5),
    ("parcelamento com sinal de 30% do valor", None),
])
def test_commission(body, expected):
    assert fields.commission(body) == expected


@pytest.mark.parametrize("body,expected", [
    ("Os débitos de IPTU serão sub-rogados no preço, na forma do art. 130 do CTN.", {"debt_iptu": "vendedor"}),
    ("Os débitos condominiais ficarão por conta do arrematante.", {"debt_condo": "comprador"}),
    ("IPTU e condomínio a partir da arrematação correrão por conta do arrematante.", {}),
    ("Há débitos de IPTU no valor total de R$ 12.345,67.", {"debt_iptu_amount": 12345.67}),
    ("Não há débitos de IPTU.", {}),
])
def test_debts(body, expected):
    assert fields.debts(body) == expected


def test_financing_and_fgts():
    assert fields.financing("Imóvel não aceita financiamento") is False
    assert fields.financing("Aceita financiamento bancário") is True
    assert fields.financing("combate ao financiamento ao terrorismo") is None
    assert fields.fgts("Permite utilização do FGTS") is True
    assert fields.fgts("Não aceita FGTS") is False


def test_registry_and_case():
    x = filled("Matr. 99.999 do 2º CRI Local. Processo nº 0000000-11.2020.8.19.0001. "
               "Leiloeiro matriculado na JUCERJA sob o nº 150.")
    assert (x.matricula, x.cartorio, x.case_number) == ("99999", "2º CRI", "0000000-11.2020.8.19.0001")
    assert fields.matricula("Oficial de Justiça Avaliador, matr. 0100000") == ""
    assert fields.cartorio("certidão do 8º Ofício do Registro de Imóveis, o referido") == "8º Ofício do Registro de Imóveis"
    assert fields.cartorio("9º Ofício de Notas") == ""


def test_address_parts():
    x = filled("", address="Rua Exemplo, 10, apto 112, bloco B, CEP 22410-001")
    assert (x.complement, x.cep) == ("Apto 112, Bloco B", "22410001")
    assert fields.cep("Rua Exemplo, 10", "Fórum: Av. Tal, 115, CEP 20020-970") == ""


def test_seller_and_extras():
    x = filled("Comitente ITAÚ UNIBANCO S/A. Apartamento mobiliado de alto padrão.")
    assert (x.seller, x.furnished, x.luxury) == ("Itaú", True, True)
    assert not filled("imóvel não mobiliado").furnished


def test_existing_values_are_kept():
    assert filled("área privativa de 50m²", area_private=70.0).area_private == 70


def test_public_description_drops_people():
    out = fields.public_description(
        "Apartamento com 2 quartos e varanda. Penhora movida por Fulano de Tal em face de Beltrano. "
        "Proprietário: Sicrano, CPF 000.000.000-00, sala 1.")
    assert out.startswith("Apartamento com 2 quartos") and "Fulano" not in out and "Sicrano" not in out


@pytest.mark.parametrize("raw,expected", [
    ("Sala comercial no Centro", "comercial"),
    ("Sítio em Maricá", "rural"),
    ("Vaga de garagem no Leblon", "garagem"),
    ("Box de garagem", "garagem"),
    ("Apartamento com vaga de garagem", "apartamento"),
    ("Casa de vila com sala", "casa"),
    ("Loja e sobreloja", "comercial"),
])
def test_kinds(raw, expected):
    assert text.kind(raw) == expected


def test_traps_seen_on_live_pages():
    assert filled("acrescida de 5% de comissão ao Leiloeiro e custas de 1%").commission == 5
    assert fields.commission("A comissão do leiloeiro e as custas de cartório de 1% pelo arrematante") is None
    assert filled("com a área de 12.625,99m²", kind="apartamento").area_total is None
    assert filled("correspondente fração de 1/680 do terreno, com 45 m²").area_land is None
    assert text.kind("Imóvel e o respectivo terreno") == "outro"


def test_traps_from_national_sites():
    assert fields.cartorio("R$ 277.630,00 RGI 723497") == ""
    assert filled("terreno 360,00m² Área construída: 398 m²").area_total == 398
    assert fields.matricula("imóvel matriculado sob o nº 12.345 do 2º RI") == "12345"
    assert fields.matricula("Leiloeiro Público, matriculado sob o nº 150") == ""
    assert geo.locate("Casa em Areal - Araruama/RJ")[0] == "Araruama"


def test_gaps_reported_by_platform_scrapers():
    assert fields.rooms("apto com 2 qts")[0] == 2
    assert fields.matricula("Matrícula: 12.345") == "12345"
    assert fields.complement("Rua X, 1, BL 02") == "Bloco 02"
    assert fields.debts("Débitos de IPTU serão quitados exclusivamente pelo adquirente.") == {"debt_iptu": "comprador"}
    assert filled("imóvel com 500 m² construídos").area_total == 500
    assert fields.public_description("Sala com 20m², confrontando com o imóvel de Fulano ou sucessores.") == ""


def test_located_at_is_not_a_country_property():
    assert text.kind("Imóvel sito à Rua X") == "outro"
    assert geo.outside_state("Casa em Uberaba (MG)")


@pytest.mark.parametrize("raw, city, office, town", [
    ("9º RGI", "Rio de Janeiro", "9º Ofício de Registro de Imóveis", "Rio de Janeiro"),
    ("6° CRI do Rio de Janeiro/RJ", "Niterói", "6º Ofício de Registro de Imóveis", "Rio de Janeiro"),
    ("07º Ofício de Registro de Imóveis da Comarca da Capital", "", "7º Ofício de Registro de Imóveis", "Rio de Janeiro"),
    ("2º CRI de Marica do Rio de Janeiro", "Maricá", "2º Ofício de Registro de Imóveis", "Maricá"),
    ("1ª Circunscrição do Registro de Imóveis de Duque de Caxias/RJ", "", "1ª Circunscrição de Registro de Imóveis",
     "Duque de Caxias"),
    ("3º Ofício de Registro de Imóveis de Teresópolis/RJ", "", "3º Ofício de Registro de Imóveis", "Teresópolis"),
    ("2º Ofício de Justiça de Niterói", "", "2º Ofício de Justiça", "Niterói"),
    ("2º Ofício de Registro de Imóveis de Campos", "", "2º Ofício de Registro de Imóveis", "Campos dos Goytacazes"),
])
def test_registry_office(raw, city, office, town):
    assert fields.registry_office(raw, city) == {"office": office, "city": town}


@pytest.mark.parametrize("raw, city", [
    ("", "Rio de Janeiro"), ("14º RGI", "Rio de Janeiro"), ("2º Ofício", "Niterói"), ("2º Ofício", ""),
    ("15º Ofício - Registro de Imóveis da 6ª Circunscrição de Niterói", ""),
    ("2º RGI de Lugarejo/RJ", "Niterói"), ("24º CRI - Duque de Caxias/RJ", ""), ("21º CRI - Rio Bonito/RJ", ""),
    ("1º RGI de Nova Iguaçu", ""), ("7ª Circunscrição de Registro de Imóveis de Niterói", ""), ("Serviço Notarial e Registro de Imóveis de Saquarema-RJ", "Saquarema"),
])
def test_registry_office_unsure(raw, city):
    assert fields.registry_office(raw, city) is None


@pytest.mark.parametrize("text, found", [
    ("Imóvel objeto da matrícula nº 75684 do 2° ORI do Rio de Janeiro/RJ.", "2° ORI do Rio de Janeiro/RJ"),
    ("Matrícula nº 4.731 do 1º Ofício de Justiça de Cachoeiras de Macacu/RJ, Livro 2.",
     "1º Ofício de Justiça de Cachoeiras de Macacu/RJ"),
    ("MATRICULADA JUNTO AO 2º OFÍCIO DE JUSTIÇA DE NITERÓI SOB O Nº 15.543", "2º OFÍCIO DE JUSTIÇA DE NITERÓI"),
    ("Matrícula nº 17.687-A do Registro de Imóveis da 7ª Circunscrição de Niterói/RJ.",
     "7ª Circunscrição de Niterói/RJ"),
    ("Escritura lavrada no 8º Ofício de Notas.", ""),
    ("Certidão do 2º Ofício de Justiça de Niterói.", ""),
])
def test_cartorio_wordings(text, found):
    assert fields.cartorio(text) == found


def test_matricula_after_an_abbreviated_number_sign():
    assert fields.matricula("constantes na matrícula sob o n.º 19.447 do Registro de Imóveis") == "19447"


@pytest.mark.parametrize("text", [
    "O imóvel está sujeito a servidão pública de passagem sob galeria, com área de 259,00 m².",
    "A área a ser locada para o Banco corresponde Área total em uso pelo BB 390 m2.",
    "Área total permitida de construção 149,69m².",
    "Área de utilização exclusiva de 73,02 m².",
])
def test_areas_that_are_not_the_property_s_size(text):
    assert fields.areas(text) == {}


def test_areas_of_exclusive_building_and_of_a_measured_plot():
    assert fields.areas("com área edificada de propriedade exclusiva de 41,38 m²") == {"private": [41.38]}
    assert fields.areas("e 30,00 m do lado esquerdo, para o lote 01, com a área de 525,00 m².") == {"land": [525.0]}


def test_one_figure_for_ground_and_total_is_the_ground():
    x = Listing("s", "u", "Casa", kind="casa", area_total=612.0, area_land=612.0)
    fields.fill(x, "Terreno com 612 m².")
    assert (x.area_total, x.area_land) == (None, 612.0)
    x = Listing("s", "u", "Casa", kind="casa", area_total=100.0, area_land=100.0)
    fields.fill(x, "Área construída de 100 m² em terreno de 100 m².")
    assert x.area_total == 100.0


@pytest.mark.parametrize("text,expected", [
    ("matrícula nº 93978-A do 8º Ofício", "93978-A"),
    ("Matrícula 47.069-A Tipo Apartamento", "47069-A"),
    ("matrícula 93978-RJ", "93978"),
])
def test_matricula_keeps_its_letter(text, expected):
    assert fields.matricula(text) == expected


@pytest.mark.parametrize("text,expected", [
    ("IPTU (exceto área maior) e Condomínio, serão quitados pelo Vendedor até a data do leilão.", ("vendedor",) * 2),
    ("Os débitos de IPTU existentes até a posse serão quitados pelo banco. Eventuais débitos de Condomínios serão "
     "quitados até a data do leilão pelo banco.", ("vendedor",) * 2),
    ("Eventuais arrolamentos; débitos; hipotecas; e indisponibilidades se sub-rogarão no preço alcançado.",
     ("vendedor",) * 2),
    ("A arrematação se dará livre e desembaraçada de todos e quaisquer débitos.", ("vendedor",) * 2),
    ("Os Débitos dos Imóveis serão abatidos do valor pago.", (None, None)),  # printed on every page of its site
    ("Débitos anteriores A compra de bens no Comprei é causa originária de aquisição de propriedade, portanto, o "
     "comprador recebe o bem desembaraçado e livre de ônus em registro público, conforme art. 130 do CTN.",
     (None, None)),  # the platform's general wording: burdens on the registry are not debts
    ("Os débitos condominiais são de responsabilidade do arrematante. Os demais débitos se sub-rogarão no preço.",
     ("vendedor", "comprador")),
    ("Exceto o que o edital ressalvar, débitos se sub-rogarão no preço.", (None, None)),
])
def test_who_pays_the_debts(text, expected):
    found = fields.debts(text)
    assert (found.get("debt_iptu"), found.get("debt_condo")) == expected


@pytest.mark.parametrize("text,expected", [
    ("Matriculado no Cartório do 2º Ofício de Justiça (Registro de Imóveis) da Comarca de Campos dos Goytacazes, sob o nº 4.353",
     "2º Ofício de Justiça (Registro de Imóveis) da Comarca de Campos dos Goytacazes"),
    ("matriculado sob nº 10.621 do Serviço Notarial e de Registro de Imóveis do 3º Ofício de Macaé/RJ", "3º Ofício de Macaé/RJ"),
    ("matrícula nº 3.402 do Serviço Notarial e Registral do 2º Ofício de Justiça de Resende/RJ.",
     "2º Ofício de Justiça de Resende/RJ"),
    ("IPTU: 351 Matrícula: 469293 Ofício: 9. FORMAS DE PAGAMENTO", "9º Ofício"),
    ("Certidão do 3º Ofício de Notas.", ""),
])
def test_cartorio_beside_the_matricula(text, expected):
    assert fields.cartorio(text) == expected


@pytest.mark.parametrize("texts,expected", [
    (("SOBRELOJA DE 17 M² NO PECHINCHA",), "comercial"),
    (("Imóvel Comercial no Centro",), "comercial"),
    (("Unidade no Ed. Centro Comercial Catete", "Prédio misto, com lojas no térreo"), "outro"),
])
def test_kind_of_shop_floors_and_mixed_buildings(texts, expected):
    assert text.kind(*texts) == expected


def test_a_title_giving_the_plot_does_not_hide_the_built_area():
    x = Listing(source="s", url="https://x.example/1", title="Imóvel Comercial - Área 5.715m²", kind="comercial")
    fields.fill(x, x.title, "Prédio Comercial - Área de terreno: 5.715 m² - Área Construída: 7.343 m²")
    assert (x.area_land, x.area_total) == (5715, 7343)


def test_the_owned_area_survives_an_exclusive_yard_mentioned_just_before():
    t = "vaga na respectiva área de uso exclusivo, com área edificada de propriedade exclusiva de 41,38 m²"
    assert fields.areas(t) == {"private": [41.38]}


def test_a_bare_plot_keeps_its_area_and_a_measured_exclusive_area_is_the_lot():
    x = Listing(source="s", url="https://x.example/1", title="Terreno", kind="terreno")
    fields.fill(x, "Terreno com área de utilização exclusiva quadrada de 681,62m², medindo 28,38m pela frente. Área total 681,62 m².")
    assert (x.area_land, x.area_total) == (681.62, 681.62)


@pytest.mark.parametrize("raw, city, name", [
    ("Rio De Janeiro Cartorio 8 Oficio Regis‐ Tro De Imove", "Rio de Janeiro",
     "8º Ofício de Registro de Imóveis do Rio de Janeiro"),
    ("Cartório Do 12O Of¿Ício De Registro De Imó- Veis Do Rio De Janeiro/Rj", "Rio de Janeiro",
     "Cartório do 12º Ofício de Registro de Imóveis do Rio de Janeiro/RJ"),
    ("1 Servico Registral De Imoveis Da Cidade Do Rio De", "Rio de Janeiro",
     "1º Ofício de Registro de Imóveis do Rio de Janeiro"),
    ("Cartorio Do 3. Oficio De Justica Da Co‐ Marca De Que", "Queimados", "3º Ofício de Justiça de Queimados"),
    ("Cartorio Do Segundo Oficio De Justica", "Teresópolis", "Cartório do 2º Ofício de Justiça"),
    ("Cartorio Do 13 Oficio De Justica Da Comarca De Cam", "Campos dos Goytacazes",
     "Cartório do 13º Ofício de Justiça da Comarca de Cam"),
    ("Oficio Unico Do Municipio De Mangaratiba", "Mangaratiba", "Ofício Único do Município de Mangaratiba"),
    ("Servico De Registro De Imoveis Barao De Cocais", "Rio de Janeiro", ""),
])
def test_a_registry_name_is_tidied_and_one_from_another_state_is_dropped(raw, city, name):
    assert fields.tidy_cartorio(raw, city) == name


@pytest.mark.parametrize("text,condo", [
    ("Eventuais dívidas relativas a cotas condominiais não se sub-rogam no preço.", "comprador"),
    ("Os débitos de condomínio não serão quitados pelo vendedor.", "comprador"),
    ("O imóvel é vendido sem sub-rogação dos débitos de condomínio no preço.", "comprador"),
    ("Os débitos de condomínio não são de responsabilidade do vendedor.", "comprador"),
    ("Os débitos se sub-rogam no preço, exceto os débitos de condomínio.", None),
    ("O arrematante não arcará com débitos de condomínio.", None),
    ("Os débitos de condomínio se sub-rogam no preço, não respondendo o arrematante.", "vendedor"),
    ("A arrematação se dará livre de débitos de condomínio.", "vendedor"),
])
def test_negation_is_read_in_every_debt_rule(text, condo):
    assert fields.debts(text).get("debt_condo") == condo
    found = documents.debts(documents.fold(text)).get("debt_condo")
    assert found in (condo, None)  # the notice reader may stay silent, never say the opposite
