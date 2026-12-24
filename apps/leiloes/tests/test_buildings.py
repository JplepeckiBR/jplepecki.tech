from screener import buildings, buildings_build


def flat(address, **kw):
    return {"kind": "apartamento", "city": "Rio de Janeiro", "address": address} | kw


def test_year_reaches_the_other_flats_of_the_building():
    a, b = flat("Rua Barão de Ubá, 441", built=1972, origin={"built": "edital"}), flat("R. Barao de Uba, N. 441")
    other = flat("Rua Barão de Ubá, 443")
    assert buildings.attach([a, b, other]) == 1
    assert (b["built"], b["origin"]) == (1972, {"built": "predio"})
    assert a["origin"] == {"built": "edital"} and "built" not in other


def test_finished_listings_teach():
    b = flat("Rua Barão de Ubá, 441")
    buildings.attach([b], [flat("Rua Barão de Ubá, 441", built=1972)])
    assert b["built"] == 1972


def test_no_year_when_blocks_differ_or_the_place_is_unclear():
    new = flat("Avenida das Américas, 7000")
    buildings.attach([new, flat("Avenida das Américas, 7000", built=1990), flat("Avenida das Américas, 7000", built=1998)])
    house = flat("Rua Barão de Ubá, 441") | {"kind": "casa"}
    nowhere, elsewhere = flat("Rua Barão de Ubá"), flat("Rua Barão de Ubá, 441") | {"city": "Niterói"}
    buildings.attach([house, nowhere, elsewhere, flat("Rua Barão de Ubá, 441", built=1972)])
    assert not any("built" in r for r in (new, house, nowhere, elsewhere))


def test_a_corrected_year_replaces_the_one_passed_on():
    a = flat("Rua Barão de Ubá, 441", built=1973, origin={"built": "edital"})
    b = flat("Rua Barão de Ubá, 441", built=1972, origin={"built": "predio"})
    buildings.attach([a, b])
    assert b["built"] == 1973
    del a["built"]
    buildings.attach([a, b])
    assert "built" not in b and "origin" not in b


TABLE = {"rua barao uba": {"441": 12}}


def test_storeys_from_the_survey():
    a = flat("Rua Barão de Ubá, 441", complement="Apto 1203, Bloco 2")
    assert buildings.attach_storeys([a], TABLE) == 1 and a["storeys"] == 12


def test_no_storeys_when_the_survey_saw_another_building():
    too_high = flat("Rua Barão de Ubá, 441", complement="Apto 1704")
    newer = flat("Rua Barão de Ubá, 441", built=2019)
    town = flat("Rua Barão de Ubá, 441") | {"city": "Niterói"}
    gone = flat("Rua Barão de Ubá, 443", storeys=12)
    assert buildings.attach_storeys([too_high, newer, town, gone], TABLE) == 0
    assert not any("storeys" in r for r in (too_high, newer, town, gone))


def test_survey_table_leaves_out_what_differs():
    names = [{"cl": "1", "completo": "Rua Barão de Ubá"}, {"cl": "2", "completo": None}]
    door = lambda cl, np, n: {"cl": cl, "np": np, "num_pavimentos": n}  # noqa: E731
    doors = [door("1", "441", 12), door("1", "443", 4), door("1", "443", 6), door("2", "1", 3), door("1", "445", 400)]
    assert buildings_build.table(names, doors) == TABLE


def test_a_street_name_that_repeats_needs_the_same_neighbourhood(monkeypatch):
    monkeypatch.setattr(buildings, "city_table", lambda: {"rua conquista": None})
    for street in ("Rua B, 200", "Rua Conquista, 200"):
        a, b, c = (flat(street, neighbourhood=n) for n in ("Santa Cruz", "Santa Cruz", "Pavuna"))
        a["built"] = 2010
        assert buildings.attach([a, b, c], []) == 1 and b["built"] == 2010 and "built" not in c
    assert buildings.place(flat("Rua B, 200")) is None


def test_a_name_two_streets_share_has_no_storeys():
    names = [{"cl": "1", "completo": "Rua Conquista"}, {"cl": "2", "completo": "Rua Conquista"}]
    table = buildings_build.table(names, [{"cl": "1", "np": "5", "num_pavimentos": 4}])
    assert table == {"rua conquista": None}
    assert buildings.attach_storeys([flat("Rua Conquista, 5", neighbourhood="Pavuna")], table) == 0
