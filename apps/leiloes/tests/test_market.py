import pytest

from screener import market

INDEX = market.load()


@pytest.mark.parametrize("bairro", [
    "Barra da Tijuca", "Recreio", "Joá", "São Conrado", "Itanhangá", "Leblon", "Ipanema", "Lagoa", "Gávea",
    "Jardim Botânico", "Copacabana", "Botafogo", "Flamengo", "Tijuca",
])
def test_priority_neighbourhoods_have_apartment_and_house_prices(bairro):
    for kind in ("apartamento", "casa"):
        m = market.find(INDEX, "Rio de Janeiro", bairro, kind)
        assert m and m["level"] == "bairro" and m["n"] >= 5 and m["ppm2"] > 1000


def test_rio_has_no_city_wide_fallback():
    assert market.find(INDEX, "Rio de Janeiro", "", "apartamento") is None
    assert market.find(INDEX, "Rio de Janeiro", "Bairro Que Não Existe", "apartamento") is None


def test_other_cities_fall_back_to_the_city():
    assert market.find(INDEX, "Niterói", "Icaraí", "apartamento")["level"] == "bairro"
    assert market.find(INDEX, "Niterói", "", "apartamento")["level"] == "cidade"


def test_a_type_without_a_figure_gets_none():
    assert market.find(INDEX, "Rio de Janeiro", "Leblon", "rural") is None
    assert market.find(INDEX, "Campos dos Goytacazes", "Centro", "casa") is None


def test_attach_adds_contract_fields_only():
    records = [{"kind": "apartamento", "city": "Rio de Janeiro", "neighbourhood": "Leblon"}, {"kind": "casa"}]
    market.attach(records)
    assert set(records[0]["market"]) == {"ppm2", "n", "level", "source", "ref", "basis", "url", "area"}
    assert "market" not in records[1]


def test_many_lots_at_one_address_are_counted():
    base = {"kind": "apartamento", "city": "Rio de Janeiro", "neighbourhood": "Anchieta"}
    crowd = [{**base, "address": f"AVENIDA CHRISOSTOMO, N. 1631 Apto {i}"} for i in range(5)]
    others = [{**base, "address": "RUA A, N. 10"}, {**base, "address": "RUA SEM NUMERO, N. SN"}]
    market.attach(crowd + others)
    assert all(r["market"]["units"] == 5 for r in crowd)
    assert all("units" not in r["market"] for r in others)
