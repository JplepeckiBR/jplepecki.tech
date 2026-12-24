from screener import buildings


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
