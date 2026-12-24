"""Errors found by the independent check of the sources; the snippets are invented in the same shapes."""
import pytest

from screener import fields, geo, text
from screener.models import Listing
from screener.scrapers import leilaopro, leiloesjudiciais, paulobotelho, suporte_next
from screener.scrapers.common import finish, photos, street_address


def listing(kind="apartamento", **kw):
    return Listing(source="s", url="u", title=kw.pop("title", "Lote"), kind=kind, **kw)


def test_share_stated_as_the_object_of_the_sale():
    t = ("Fração ideal de 1/8 (12,5%) atribuída no R.01 a herdeira, do imóvel. Valor proporcional da fração ideal "
         "de 1/8 (12,5%) objeto do leilão: R$ 27.125,00")
    assert fields.fill(listing("casa"), t).share == 12.5


def test_gustavo_uses_the_domain_whose_lot_links_work():
    assert suporte_next.SITES["Gustavo Lourenço"][0] == "https://www.gustavoleiloeiro.com.br"


@pytest.mark.parametrize("kind,description,notice,expected", [
    ("terreno", "Lote de terreno.", "Lote de terreno com a área de 360,00m², medindo 12m. Averba-se que foi construído "
     "um prédio de uso residencial com a área construída de 128,97m²", ("casa", 360.0, 128.97)),
    ("comercial", "uma vaga, uma sala, seis quartos, duas cozinhas, área de serviços", "", ("casa", None, None)),
    ("comercial", "Loja com sala comercial", "", ("comercial", None, None)),
])
def test_paulo_botelho_house(kind, description, notice, expected):
    x = listing(kind)
    paulobotelho._house(x, description, notice)
    assert (x.kind, x.area_land, x.area_total) == expected


def test_parish_is_not_the_freguesia_neighbourhood():
    assert geo.canonical_bairro("Freguesia de Jacarepaguá") == ""
    assert geo.locate("Estrada dos Bandeirantes, 22211, Freguesia de Jacarepaguá, Rio de Janeiro") == (geo.RIO, "")
    assert geo.locate("Avenida Brasil, Freguesia de Campo Grande, Rio de Janeiro")[1] == ""
    assert geo.locate("Rua X, 1, bairro Freguesia, Rio de Janeiro")[1] == "Freguesia"
    assert geo.canonical_bairro("Freguesia") == "Freguesia"


def test_a_sports_centre_is_not_centro():
    assert geo.locate("Área - Centro Esportivo Exemplo - Rio de Janeiro/RJ") == (geo.RIO, "")


def test_city_is_one_of_the_states():
    assert geo.canonical_city("Campo Grande") == geo.RIO
    assert geo.canonical_city("Lugar Nenhum") == ""
    assert finish(listing("terreno", city="Campo Grande", address="Avenida Brasil, Campo Grande"), "").city == geo.RIO


def _lot(description, today="2027-01-01", **page):
    return (f'<meta name="description" content="Imóvel - Rio de Janeiro/RJ"><div id="collapseDescricao">{description}</div>')


def test_address_line_that_closes_a_description():
    x = leilaopro.parse_detail(_lot("Casa 9 do Condomínio Exemplo, 2 quartos, R. Bahia, 599 - Araras, Teresópolis - RJ, 25957-025"),
                               "https://e.com/venda-direta/bem_id/1", "Rafael Coutinho", {})
    assert (x.address, x.city, x.neighbourhood, x.cep) == ("R. Bahia, 599", "Teresópolis", "Araras", "25957025")


def test_floors_are_not_a_house_number():
    assert fields.complement("CASA 2 PAVIMENTOS EM CONDOMÍNIO") == ""


def test_third_date_does_not_replace_the_first_round():
    rounds = leilaopro.live_rounds({1: 360000, 2: 270000}, {1: "2026-09-01", 2: "2026-10-31", 3: "2027-07-28"},
                                   270000, "2027-01-01")
    assert rounds == [("2026-09-01", 360000), ("2027-07-28", 270000)]


def test_counts_that_are_not_the_lots():
    assert fields.fill(listing("comercial"), "antiga clínica, 7 quartos").bedrooms is None
    assert fields.fill(listing("terreno"), "edifício com 25 vagas de garagem").parking is None
    assert finish(listing("casa", area_land=1.0), "").area_land is None
    assert finish(listing("apartamento", area_land=11000.0), "").area_land is None
    assert fields.rooms("Nº de Pavimentos: 3. Quartos: 4.")[0] == 4


def test_placeholder_pictures_are_dropped():
    assert photos(["https://e.com/a/placehold-realestate.jpg", "https://e.com/a/1.jpg"]) == ["https://e.com/a/1.jpg"]


@pytest.mark.parametrize("raw,expected", [
    ("Estrada Exemplo-Araras, com todas as suas benfeitorias", "Estrada Exemplo-Araras"),
    ("Avenida Exemplo, 111, Parque X, Campos/RJ, imóvel com Inscrição nº 1", "Avenida Exemplo, 111, Parque X, Campos/RJ"),
    ('Av. Exemplo, nº 520 ("Shopping"), Recreio , e a correspondente fração', 'Av. Exemplo, nº 520 ("Shopping"), Recreio'),
    ('Terreno confrontando com a Avenida “25” e a Rua “29”', ""),
    ("Avenida “25”", ""),
])
def test_address_fragments(raw, expected):
    assert street_address(raw).replace('"', "").replace("(Shopping", '("Shopping"').strip() == expected.replace('"', "").replace("(Shopping", '("Shopping"')


def test_street_found_in_the_description():
    assert street_address("Exemplo da Costa, Amparo, Nova Friburgo/RJ",
                          "medindo 20m de testada para a rua Exemplo da Costa; 14m") == "Rua Exemplo da Costa, Amparo, Nova Friburgo/RJ"
    assert street_address("LEILÃO VENDA DIRETA", "IMÓVEL: SHOPPING EXEMPLO - Avenida das Américas, 3255 - Loja 265").startswith("Avenida das Américas, 3255")


def test_neighbourhood_called_cidade():
    assert geo.district("Tanguá", "Rua X, 84, Cidade Satélite, Tanguá/RJ") == "Cidade Satélite"


def test_charges_except_iptu_come_out_of_the_price():
    t = ("Eventuais ônus correrão por conta do arrematante, exceto eventuais débitos de IPTU que serão sub-rogados no "
         "valor da arrematação, bem como os débitos de condomínio que também serão subrogados no preço.")
    assert fields.debts(t) == {"debt_iptu": "vendedor", "debt_condo": "vendedor"}


@pytest.mark.parametrize("statement,expected", [
    ("O imóvel está vago, livre para ocupação imediata", "livre"),
    ("O imóvel está vago e ocupa um ponto de grande circulação", "livre"),
    ("O imóvel será obrigatoriamente locado ao Banco Exemplo", "ocupado"),
    ("apartamento com 1 vaga", "desconhecido"),
])
def test_occupancy(statement, expected):
    assert text.occupancy(statement) == expected


def test_lawsuit_named_on_the_page():
    assert fields.flags("Consta ação nº 0000000-00.2026.8.19.0001, em trâmite") == ["acao_judicial"]


def test_repeated_minimum_is_not_a_second_one():
    item = {"lote_id": 1, "leilao_id": 1, "nm_titulo_lote": "Casa - Tanguá/RJ", "nm_cidade": "Tanguá",
            "vl_lanceinicial": "100.00", "vl_lanceinicialsegundoleilao": "100.00", "dt_fechamento": "2099-01-01 10:00:00"}
    assert leiloesjudiciais.parse_item(item, "Rio Leilões", "https://e.com").price_2 is None


def test_sindicato_attributed_value_and_area_in_the_headline():
    from datetime import date

    from screener.scrapers import sindicato
    body = ("No dia 02/02/2027 às 13h, será vendido em leilão a partir do valor de avaliação ou, no dia 04/02/2027, "
            "desde que não seja preço vil (ou seja, 50% do valor da avaliação), o imóvel localizado na Av. Atlântica, 2172, "
            "apto 701, Copacabana. VALOR ATRIBUÍDO: R$11.000.000,00 (onze milhões de reais).")
    post = {"url": "u", "title": "APARTAMENTO NA AV. ATLÂNTICA – COPACABANA – 500M² – 4 VAGAS", "published": "2026-12-20"}
    (x,) = sindicato.parse_notice(f'<div class="post-content">{body}</div>', post, today=date(2026, 12, 23))
    assert (x.appraisal, x.price_1, x.price_2) == (11_000_000, 11_000_000, 5_500_000)
    assert "2172" in x.address and x.neighbourhood == "Copacabana"


def test_second_review_cases():
    from screener import fields, text
    from screener.scrapers import common
    found = fields.areas("Área total do terreno 432,00m²; Área total construída 201,71m²; Área privativa edificada 34,28m² (IPTU).")
    assert found == {"land": [432.0], "total": [201.71], "private": [34.28]}
    assert text.kind("9ª Vara de Fazenda Pública da Capital. Apartamento 202") == "apartamento"
    assert text.kind("Fazenda Boa Vista") == "rural"
    assert common.photos(["https://a.b/x.jpg", "https://a.b/matricula.pdf"]) == ["https://a.b/x.jpg"]


def test_same_price_at_one_number_on_two_sites():
    from screener.dedupe import groups
    from screener.models import Listing

    def lot(source, url, **kw):
        return Listing(source, url, "", **{"address": "Rua José Borges, 199", "city": "Rio de Janeiro", "kind": "casa",
                                           "price_1": 900000.0, "price_2": 450000.0, "date_1": "2027-02-15 13:00", **kw})
    a, b = lot("Leilão Brasil", "u1"), lot("Mondaini Leilões", "u2", address="R. José Borges, 199 - Irajá")
    assert len(groups([a, b])) == 1
    assert len(groups([a, lot("Mondaini Leilões", "u2", price_1=900001.0, price_2=450001.0)])) == 2
    assert len(groups([a, lot("Mondaini Leilões", "u2", date_1="2027-03-01 13:00")])) == 2
    assert len(groups([a, lot("Caixa", "u2")])) == 2


def test_a_direct_sale_with_two_rounds_keeps_the_second():
    body = ("<h2>Apartamento</h2><p>Avaliado Em: R$ 8.000.000,00 Lance Inicial: R$ 8.000.000,00 "
            "Lance Inicial para Segundo Leilão: R$ 4.000.000,00</p>")
    card = {"url": "https://p.example/leiloes/venda-direta-x/1", "address": "Rua das Amostras, 10",
            "dates": ["2027-02-17 14:00", "2027-02-18 14:00"], "case": ""}
    x = paulobotelho.parse_detail(body, card)
    assert (x.price_1, x.price_2, x.date_2) == (8_000_000, 4_000_000, "2027-02-18 14:00")
