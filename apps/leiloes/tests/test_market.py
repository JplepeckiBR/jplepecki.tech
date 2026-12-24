import pytest

from screener import market, market_build, streets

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
    assert set(records[0]["market"]) == {"ppm2", "n", "level", "source", "ref", "basis", "url", "area", "p25", "p75"}
    assert "market" not in records[1]


def test_many_lots_at_one_address_are_counted():
    base = {"kind": "apartamento", "city": "Rio de Janeiro", "neighbourhood": "Anchieta"}
    crowd = [{**base, "address": f"AVENIDA CHRISOSTOMO, N. 1631 Apto {i}"} for i in range(5)]
    others = [{**base, "address": "RUA A, N. 10"}, {**base, "address": "RUA SEM NUMERO, N. SN"}]
    market.attach(crowd + others)
    assert all(r["market"]["units"] == 5 for r in crowd)
    assert all("units" not in r["market"] for r in others)


@pytest.mark.parametrize("address", [
    "Av. Delfim Moreira, 54", "AVENIDA DELFIM MOREIRA, N. 54", "Av Delfim Moreira nº 54 - apto 401",
    "Avenida Delfim Moreira 54",
])
def test_the_same_street_however_it_is_written(address):
    assert streets.of_address(address) == streets.key("AVN DELFIM MOREIRA") == "avenida delfim moreira"


@pytest.mark.parametrize("listing, registry", [
    ("R. Visconde de Pirajá, 3", "RUA DE VISC PIRAJA"),
    ("Avenida Nossa Senhora de Copacabana, 1", "AVN DE N/S COPACABANA"),
    ("Rua Professor Manuel Ferreira, N. 89", "RUA PROF MANUEL FERREIRA"),
    ("Est. dos Bandeirantes, N. 7700", "ETR DOS BANDEIRANTES"),
    ("Praia de Botafogo 360", "PRA DE BOTAFOGO"),
    ("Rua Nelson Xavier, 10", "RUA NELSON XAVIER (ATOR)"),
    ("Rua 5", "RUA 5"),
])
def test_abbreviations_match(listing, registry):
    assert streets.of_address(listing) == streets.key(registry) != ""


def test_no_guessing():
    assert streets.of_address("Rua Delfim Carlos, 1") != streets.key("AVN DELFIM MOREIRA")
    assert streets.of_address("Rua Delfim Moreira, 1") != streets.key("AVN DELFIM MOREIRA")
    assert streets.of_address("Lote 3 da quadra B") == ""
    assert streets.of_address("") == ""


def test_narrowest_group_wins():
    b = str(market.band(260))
    groups = {"rua x": {"": [1, 20, 90, 1, 2], b: [2, 9, 260, 1, 3]}, "": {b: [3, 50, 240, 2, 4]}}
    assert market.narrowest(groups, "rua x", 260) == ("rua", [2, 9, 260, 1, 3])
    assert market.narrowest(groups, "rua x", 60) == ("rua", [1, 20, 90, 1, 2])
    assert market.narrowest(groups, "rua y", 260) == ("faixa", [3, 50, 240, 2, 4])
    assert market.narrowest(groups, "", 60) is None
    assert market.narrowest(groups, "rua x", None) == ("rua", [1, 20, 90, 1, 2])


def test_small_groups_are_not_published_and_single_sales_never_are():
    def sale(ppm2, street, area=90, month=100):
        return (month, "LEBLON", "apartamento", ppm2, area, street)

    few = [sale(10_000 + i, "rua a") for i in range(market_build.MIN_NARROW - 1)]
    enough = [sale(20_000 + i, "rua b") for i in range(market_build.MIN_NARROW)]
    narrow = market_build.itbi_narrow(few + enough)["leblon"]["apartamento"]
    assert "rua a" not in narrow and narrow["rua b"][""][:2] == [20_004, market_build.MIN_NARROW]
    for groups in market.load_narrow().values():
        for by_street in groups.values():
            assert all(v[1] >= market_build.MIN_NARROW for bands in by_street.values() for v in bands.values())


def test_attach_uses_the_street_for_an_expensive_flat():
    base = {"kind": "apartamento", "city": "Rio de Janeiro", "neighbourhood": "Leblon", "area_private": 260}
    records = [{**base, "address": "Av. Delfim Moreira, 54"}, {**base, "address": "Rua Que Não Existe, 1"}]
    market.attach(records)
    beach, unknown = (r["market"] for r in records)
    assert beach["level"] == "rua" and unknown["level"] == "faixa"
    assert beach["basis"] == unknown["basis"] == "transaction"
    assert beach["ppm2"] > market.find(INDEX, "Rio de Janeiro", "Leblon", "apartamento")["ppm2"]
