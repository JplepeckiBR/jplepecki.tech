import statistics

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
    assert set(records[0]["market"]) == {"ppm2", "n", "level", "source", "ref", "basis", "url", "area", "err", "err80"}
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


MODEL = market.load_model()


def price(hood, area=100, street="", number="", kind="apartamento"):
    return market.model_price(MODEL, hood, kind, area, street, number)


def test_the_beach_street_is_worth_more_than_the_neighbourhood():
    for hood, street in (("leblon", "avenida delfim moreira"), ("ipanema", "avenida vieira souto"),
                         ("copacabana", "avenida atlantica"), ("barra da tijuca", "avenida lucio costa")):
        assert price(hood, 200, street)["street"] > 1.15, street


def test_attach_uses_the_street_for_an_expensive_flat():
    base = {"kind": "apartamento", "city": "Rio de Janeiro", "neighbourhood": "Leblon", "area_private": 260}
    records = [{**base, "address": "Av. Delfim Moreira, 54"}, {**base, "address": "Rua Que Não Existe, 1"}]
    market.attach(records)
    beach, unknown = (r["market"] for r in records)
    assert beach["level"] == "rua" and unknown["level"] == "bairro"
    assert beach["ppm2"] > 1.4 * unknown["ppm2"] and beach["err"] < unknown["err"]
    assert beach["x_street"] > 1.4 and "x_street" not in unknown


def test_an_address_in_the_wrong_neighbourhood_is_priced_where_it_is():
    assert market.hood_of(MODEL, "gavea", "apartamento", "estrada gavea", "681") == "sao conrado"
    assert market.hood_of(MODEL, "sao conrado", "apartamento", "estrada gavea", "681") == "sao conrado"
    # A street the named neighbourhood does not have may be another one with the same name: nothing moves.
    assert market.hood_of(MODEL, "leblon", "apartamento", "estrada gavea", "681") == "leblon"
    record = {"kind": "apartamento", "city": "Rio de Janeiro", "neighbourhood": "Gávea", "area_total": 260,
              "address": "Estrada da Gávea, nº 681"}
    market.attach([record])
    assert record["market"]["hood"] == "São Conrado"


def test_no_small_group_is_published():
    for kinds in MODEL["hoods"].values():
        for h in kinds.values():
            assert h["n"] >= 5
            for _, sales, _, buildings in h["streets"].values():
                assert sales >= 3 and all(n >= 3 for _, n in buildings.values())


def test_one_unpublished_sale_nearby_is_enough_to_stay():
    here = {"apartamento": {"streets": {"rua a": [0.1, 9, {"0": 0.1, "1": None}, {}]}}}
    there = {"apartamento": {"streets": {"rua a": [0.1, 9, {"1": 0.2, "2": 0.1}, {}]}}}
    model = {"hoods": {"x": here, "y": there}}
    assert market.hood_of(model, "x", "apartamento", "rua a", "250") == "x"
    assert market.hood_of(model, "x", "apartamento", "rua a", "450") == "y"
    # And it is not enough to move there.
    assert market.hood_of(model, "y", "apartamento", "rua a", "50") == "x"
    assert market.hood_of({"hoods": {"x": {"apartamento": {"streets": {"rua a": [0.1, 9, {"3": 0.1}, {}]}}}, "y": here}},
                          "x", "apartamento", "rua a", "250") == "x"


def test_very_large_flats_carry_their_own_error():
    small, huge = price("copacabana", 200, "avenida atlantica"), price("copacabana", 500, "avenida atlantica")
    assert market.error_class("apartamento", small) == "rua"
    assert market.error_class("apartamento", huge) == "enorme_orla"
    assert market._error({}, {}, "apartamento", huge)[0] > 35, "past the limit of the page: no estimate"


def test_errors_say_how_much_is_known():
    e = {"basis": "transaction"}
    p = {"n_building": 9, "n_street": 40, "spread": 0.1, "size": 90, "street": 1, "f": 1}
    error = lambda **over: market._error(e, {}, "apartamento", {**p, **over})  # noqa: E731
    assert error() == market.ERRORS["predio"]
    assert error() < error(n_building=0) < error(n_building=0, n_street=2) < error(n_building=0, spread=0.3)
    assert error(f=1.5) > error() and error(n_building=0, f=1.5) > error(n_building=0)
    for kinds in MODEL["hoods"].values():
        assert all(0.3 < h.get(f, 1) < 6 for h in kinds.values() for f in ("f", "f_building"))


def sale(ppm2, street, number, area=90, month=100, hood="leblon"):
    return (month, hood, "apartamento", ppm2, area, street, str(number))


def test_the_fit_finds_what_was_put_in():
    pytest.importorskip("numpy")
    from screener import market_model

    plain = [sale(20_000, f"rua {i}", i + 1) for i in range(30) for _ in range(4)]
    beach = [sale(40_000, "avenida x", 200 * i + 1) for i in range(12) for _ in range(4)]
    tower = [sale(60_000, "avenida x", 77) for _ in range(300)]
    one_low = [sale(1_000, "avenida x", 1)]
    model = market_model.published(market_model.fit(plain + beach + tower + one_low))
    at = lambda *a: market.model_price(model, "leblon", "apartamento", 90, *a)["ppm2"]  # noqa: E731
    assert at("rua 3", "4") == pytest.approx(20_000, rel=0.08)
    assert at("avenida x", "77") == pytest.approx(60_000, rel=0.05)
    # 300 sales of one tower do not set the price of the rest of the street, nor does one odd transfer.
    assert at("avenida x", "801") == pytest.approx(40_000, rel=0.15)
    assert at("avenida x", "1") == pytest.approx(40_000, rel=0.15)


def flat(ppm2, street, number, area=90, month=100):
    return (month, "LEBLON", "apartamento", ppm2, area, street, str(number))


def test_one_building_counts_for_a_few_sales_only():
    tower = [flat(40_000, "rua a", 1117, area=46) for _ in range(170)]
    others = [flat(25_000, "rua a", n) for n in range(1, 13)]
    stats = market_build.summarise(tower + others)
    assert stats["median"] == 25_000 and stats["area"] == 90 and stats["dominated"]
    assert market_build.summarise(tower + others, cap=None)["median"] == 40_000
    assert market_build.itbi_entries(tower + others, "")[0]["ppm2"] == 25_000


def test_without_a_cap_the_quartiles_are_the_usual_ones():
    values = [3, 9, 4, 1, 12, 7, 8]
    assert market_build.quartiles([(v, 1.0) for v in values]) == pytest.approx(statistics.quantiles(values, n=4))


@pytest.mark.parametrize("address, number", [
    ("Av. Delfim Moreira, 54", "54"), ("RUA PRUDENTE DE MORAIS, N. 1375", "1375"), ("Av. Atlântica, nº 2.172", "2172"),
    ("Rua Souza Lima 185", "185"), ("Rua Bulhões de Carvalho, nº 632 - apto 301", "632"), ("Rua 5", ""),
    ("Rua A, Lote 3", ""), ("Estrada da Gávea, s/n", ""),
])
def test_street_number(address, number):
    assert streets.number_of(address) == number
