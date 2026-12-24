import io
import json
import zipfile
from pathlib import Path

import httpx
import pytest

from screener import geocode
from screener.http import Blocked

HEAD = ["COD_MUNICIPIO", "CEP", "DSC_LOCALIDADE", "NOM_TIPO_SEGLOGR", "NOM_TITULO_SEGLOGR", "NOM_SEGLOGR",
        "NUM_ENDERECO", "LATITUDE", "LONGITUDE", "NV_GEO_COORD"]
RIO, NITEROI = "3304557", "3303302"


def door(town, cep, place, name, number, lat, lon, level="1", title="", kind="RUA"):
    return [town, cep, place, kind, title, name, str(number), str(lat), str(lon), level]


ROWS = [
    # A long street, a door every ten numbers.
    *[door(RIO, "20950340", "ENGENHO NOVO", "SANTA CRUZ", n, -22.90 - n / 1e5, -43.27, title="VISCONDE DE")
      for n in range(10, 600, 10)],
    # One name in two neighbourhoods.
    *[door(RIO, c, p, "UM", n, lat - n / 1e5, -43.5) for c, p, lat in
      (("21000001", "BANGU", -22.87), ("23000002", "COSMOS", -22.97)) for n in range(1, 20)],
    # The same number at both ends of town, with no way to tell.
    door(RIO, "22000000", "TIJUCA", "DUPLA", 5, -22.92, -43.23), door(RIO, "22000000", "TIJUCA", "DUPLA", 5, -22.93, -43.23),
    door(NITEROI, "24020000", "CENTRO", "AMARAL PEIXOTO", 327, -22.893, -43.124, title="ERNANI DO", kind="AVENIDA"),
    door(NITEROI, "24020000", "CENTRO", "CURTA", 0, -22.8930, -43.1200), door(NITEROI, "24020000", "CENTRO", "CURTA", 0, -22.8935, -43.1200),
    door(NITEROI, "24020000", "CENTRO", "CURTA", 0, -22.8940, -43.1200),
    # A name in two neighbourhoods 2 km apart; only the far one has number 40.
    *[door(RIO, "23500001", "PACIENCIA", "GEMEA", n, -22.900 - n / 1e5, -43.640) for n in (2, 4, 6, 290, 292)],
    *[door(RIO, "23500002", "COSMOS NOVO", "GEMEA", n, -22.918 - n / 1e5, -43.640) for n in (38, 40, 42)],
    # One long street, cut by the border between two neighbourhoods.
    *[door(RIO, "23500005", "PACIENCIA", "COMPRIDA", n, -22.900 - n / 1e5, -43.650) for n in range(2, 300, 40)],
    *[door(RIO, "23500006", "COSMOS NOVO", "COMPRIDA", n, -22.900 - n / 1e5, -43.650) for n in range(310, 2400, 100)],
    # Two "Rua Projetada B" in one neighbourhood.
    door(RIO, "23500003", "PACIENCIA", "PROJETADA B", 85, -22.901, -43.641), door(RIO, "23500004", "PACIENCIA", "PROJETADA B", 20, -22.915, -43.641),
    door(NITEROI, "24020000", "CENTRO", "LONGE", 9, -20.0, -43.0, level="6"),  # the middle of a district
]


@pytest.fixture(scope="module")
def register(tmp_path_factory):
    path = tmp_path_factory.mktemp("geo") / "index.sqlite"
    geocode.build(iter([HEAD, *ROWS]), path)
    return geocode.Register(path)


def at(address, where="", city="Rio de Janeiro", **more):
    return {"address": address, "neighbourhood": where, "city": city, **more}


def test_the_door_itself(register):
    found = register.find(at("RUA VISC. DE SANTA CRUZ, N. 280", "Engenho Novo"))
    assert found == {"lat": -22.9028, "lon": -43.27, "precision": "numero", "source": "cnefe"}


def test_a_missing_door_between_two_near_ones_is_marked_as_near(register):
    found = register.find(at("Rua Visconde de Santa Cruz, nº 283", "Engenho Novo"))
    assert found["precision"] == "proximo" and found["lat"] == -22.9028


def test_a_number_far_past_the_end_of_the_street_is_not_placed_on_it(register):
    assert register.find(at("Rua Visconde de Santa Cruz, 4000", "Engenho Novo"))["precision"] == "bairro"


def test_a_repeated_street_name_needs_the_neighbourhood_or_the_cep(register):
    assert register.find(at("Rua Um, 5")) is None
    assert register.find(at("Rua Um, 5", "Cosmos"))["lat"] < -22.95
    assert register.find(at("Rua Um, 5", cep="21000001"))["lat"] > -22.9


def test_one_number_in_two_places_is_not_a_door(register):
    assert register.find(at("Rua Dupla, 5", "Tijuca"))["precision"] == "bairro"


def test_a_shortened_name_is_found_in_its_neighbourhood_only(register):
    assert register.find(at("AVENIDA AMARAL PEIXOTO, N. 327", "Centro", "Niterói"))["precision"] == "numero"
    assert register.find(at("AVENIDA AMARAL PEIXOTO, N. 327", "", "Niterói")) is None
    assert register.find(at("Rua Dois, 5", "Cosmos"))["precision"] == "bairro"  # never taken for "Rua Um"


def test_a_street_far_from_the_stated_neighbourhood_is_another_street(register):
    assert register.find(at("Rua Visconde de Santa Cruz, 280"))["precision"] == "numero"
    assert register.find(at("Rua Visconde de Santa Cruz, 280", "Bangu"))["precision"] == "bairro"


def test_the_stated_neighbourhood_beats_a_better_number_elsewhere(register):
    assert register.find(at("Rua Gêmea, 4", "Paciência"))["precision"] == "numero"
    assert register.find(at("Rua Gêmea, 40", "Paciência"))["precision"] == "bairro"  # the other street is 2 km away
    assert register.find(at("Rua Gêmea, 40", "Cosmos Novo"))["precision"] == "numero"
    assert register.find(at("Rua Gêmea, 40")) is None  # two streets, none stated
    assert register.find(at("Rua Gêmea, 40", "Bairro Desconhecido")) is None


def test_the_very_door_over_the_border_beats_a_guess_on_this_side(register):
    guess = {"lat": -22.902, "lon": -43.650, "precision": "rua", "source": "cnefe"}
    found = register.better_door(at("Rua Comprida, 610", "Paciência"), guess)
    assert found["precision"] == "numero" and round(found["lat"], 4) == -22.9061
    assert register.better_door(at("Rua Comprida, 660", "Paciência"), guess) == guess  # nobody has that number
    close = {"lat": -22.9058, "lon": -43.650, "precision": "proximo", "source": "rio"}
    assert register.better_door(at("Rua Comprida, 610", "Paciência"), close) == close
    twin = {"lat": -22.9005, "lon": -43.640, "precision": "proximo", "source": "cnefe"}  # a namesake 2 km away has it
    assert register.better_door(at("Rua Gêmea, 40", "Paciência"), twin)["precision"] == "bairro"


def test_the_ads_own_cep_is_not_overruled(register):
    guess = {"lat": -22.9008, "lon": -43.650, "precision": "proximo", "source": "cnefe"}
    assert register.better_door(at("Rua Comprida, 610", "Paciência"), guess)["precision"] == "numero"
    assert register.better_door(at("Rua Comprida, 610", "Paciência", cep="23500005"), guess)["precision"] == "bairro"


def test_the_middle_of_a_street_gives_way_when_close_numbers_stand_elsewhere(register):
    guess = {"lat": -22.902, "lon": -43.650, "precision": "rua", "source": "nominatim"}
    assert register.better_door(at("Rua Comprida, 615", "Paciência"), guess)["precision"] == "bairro"  # 610 is 400 m on
    assert register.better_door(at("Rua Comprida, 200", "Paciência"), guess) == guess  # 202 is right here
    assert register.better_door(at("Rua Comprida, 660", "Paciência"), guess) == guess  # nothing within 30 numbers


def test_a_doubtful_address_gets_no_precise_position(register, tmp_path, monkeypatch):
    listed = geocode._load(geocode.DOUBTFUL)["enderecos"]
    assert listed and all(all(geocode._place_of(d["cidade"], d["bairro"], d["endereco"])) for d in listed)
    monkeypatch.setattr(geocode, "DOUBTFUL", tmp_path / "d.json")
    (tmp_path / "d.json").write_text('{"enderecos": [{"cidade": "Rio de Janeiro", "bairro": "Paciencia", "endereco": "RUA GEMEA, N. 4"}]}')
    records = [at(a, "Paciência", geo={"lat": -22.9, "lon": -43.64, "precision": "numero", "source": "cnefe"})
               for a in ("Rua Gêmea, 4, apto 2", "Rua Gêmea, 6")]
    geocode._withhold(records, register)
    assert [r["geo"]["precision"] for r in records] == ["bairro", "numero"]


def test_two_guesses_far_apart_are_no_position(register):
    r = at("Rua Comprida, 611", "Paciência", geo={"lat": -22.902, "lon": -43.650, "precision": "proximo", "source": "cnefe"})
    geocode._improve(r, r["geo"] | {"lat": -22.9025}, register)
    assert r["geo"]["precision"] == "proximo"
    geocode._improve(r, r["geo"] | {"lat": -22.9055, "source": "rio"}, register)
    assert r["geo"]["precision"] == "bairro"


def test_a_name_that_is_no_name_needs_its_cep(register):
    assert register.find(at("Rua Projetada B, 85", "Paciência"))["precision"] == "bairro"
    assert register.find(at("Rua Projetada B, 85", "Paciência", cep="23500003"))["precision"] == "numero"
    assert register.find(at("Rua 1, 5", "Cosmos"))["precision"] == "numero"  # "Rua Um", all in one place there
    for name in ("rua 5", "rua b", "rua projetada c", "rua dois", "rua vinte e um", "avenida projetada"):
        assert geocode.generic(name), name
    for name in ("rua 25 marco", "rua quinze novembro", "rua nova", "rua dez dezembro"):
        assert not geocode.generic(name), name


def test_an_answer_from_outside_must_agree_with_the_ad(register):
    here, far = {"lat": -22.9005, "lon": -43.640}, {"lat": -22.918, "lon": -43.640}
    record = at("Rua Gêmea, 40", "Paciência")
    assert register.fits(record, here) and not register.fits(record, far)
    assert not register.fits(at("Rua Projetada B, 85", "Paciência"), here)


def test_two_positions_for_one_address_are_both_dropped(register):
    def r(lat, address="Rua Gêmea, 40"):
        return at(address, "Paciência", geo={"lat": lat, "lon": -43.64, "precision": "numero", "source": "cnefe"})
    records = [r(-22.900), r(-22.906), r(-22.900, "Rua Gêmea, 42"), r(-23.2)]
    geocode._settle(records, register)
    assert [x["geo"]["precision"] for x in records] == ["bairro", "bairro", "numero", "numero"]


def test_a_short_street_without_numbers_and_an_unknown_district(register):
    assert register.find(at("Rua Curta, S/N", "Centro", "Niterói"))["precision"] == "rua"
    assert register.find(at("Rua Longe, 9", "", "Niterói")) is None
    assert register.find({"city": "Niterói"}) is None


class Json:
    """Answers the city's map and Nominatim from a function, and remembers the questions."""

    def __init__(self, answer):
        self.asked, self.answer, self.http = [], answer, self

    def _response(self, url):
        self.asked.append(url)
        status, value = self.answer(url)
        return httpx.Response(status, json=value, request=httpx.Request("GET", url))

    get = _response


def city_map(url):
    if "Trechos" in url:
        if "cod_trecho+%3E+0" not in url:
            return 200, {"features": []}
        return 200, {"features": [
            {"attributes": {"cod_trecho": i, "cl": c, "completo": n, "bairro": b}} for i, (c, n, b) in enumerate((
                ("000001", "Rua Nova", "Tijuca"), ("000002", "Rua Um", "Bangu"), ("000003", "Rua Um", "Cosmos")), 1)]}
    return 200, {"features": [
        {"attributes": {"cl": "000001", "np_int": 40}, "geometry": {"x": -43.2, "y": -22.9}}]}


def test_the_citys_map_answers_many_addresses_at_once(tmp_path):
    client = Json(city_map)
    records = [at("Rua Nova, 40", "Tijuca"), at("Rua Nova, 52", "Tijuca"), at("Rua Nova, 400", "Tijuca"),
               at("Rua Um, 40"), at("Rua Nova, 40", "Bangu")]
    found = geocode.CityMap(client, tmp_path).find(records, lambda: False)
    assert [f and f["precision"] for _, f in sorted(found.items())] == ["numero", "proximo", None, None, "numero"]
    asked = len(client.asked)
    assert asked == 6  # two pages of streets, the doors near the numbers, whether the street has any, two pages of its line
    geocode.CityMap(client, tmp_path).find(records, lambda: False)
    assert len(client.asked) == asked + 4  # the list of streets was kept


HIT = {"lat": "-22.9", "lon": "-43.1", "boundingbox": ["-22.9001", "-22.8999", "-43.1001", "-43.0999"],
       "address": {"road": "Rua Nova", "house_number": "40", "city": "Niterói", "suburb": "Icaraí"}}


def test_nominatim_counts_only_the_same_street_and_place():
    record = at("Rua Nova, 40", "Icaraí", "Niterói")
    assert geocode.read_answer([HIT], record)["precision"] == "numero"
    other = {**HIT, "address": {**HIT["address"], "house_number": ""}}
    assert geocode.read_answer([other], record)["precision"] == "rua"
    assert geocode.read_answer([{**other, "boundingbox": ["-22.95", "-22.9", "-43.1", "-43.0"]}], record) is None
    assert geocode.read_answer([HIT], at("Rua Nova, 40", "Centro", "Niterói")) is None
    assert geocode.read_answer([HIT], at("Rua Velha, 40", "Icaraí", "Niterói")) is None
    assert geocode.read_answer([], record) is None


def test_attach_asks_once_and_keeps_the_answer(tmp_path, monkeypatch, register):
    monkeypatch.setattr(geocode, "download", lambda *a: None)
    monkeypatch.setattr(geocode, "Register", lambda path: register)
    monkeypatch.setattr(geocode.time, "sleep", lambda s: None)
    client = Json(lambda url: (200, [HIT]))
    records = [at("Rua Nova, 40", "Icaraí", "Niterói", geo={"lat": 1, "lon": 1, "precision": "numero", "source": "x"}),
               at("Rua Nova, 40", "Icaraí", "Niterói"), at("Rua Nenhuma, 3", "Icaraí", "Niterói")]
    assert geocode.attach(records, client, tmp_path) == {"numero": 2, "sem": 1}
    assert records[0]["geo"]["source"] == "nominatim" and len(client.asked) == 2
    geocode.attach(records, client, tmp_path)
    assert len(client.asked) == 2  # the address nobody knew is not asked about again either
    kept = (tmp_path / "respostas.json").read_text(encoding="utf-8")
    assert "Nova" not in kept and len(json.loads(kept)) == 2


def test_a_refusal_ends_the_questions_but_not_the_run(tmp_path, monkeypatch, register):
    monkeypatch.setattr(geocode, "download", lambda *a: None)
    monkeypatch.setattr(geocode, "Register", lambda path: register)
    client = Json(lambda url: (429, []))
    records = [at("Rua Nova, 40", "", "Niterói"), at("Rua Nova, 50", "", "Niterói")]
    assert geocode.attach(records, client, tmp_path) == {"sem": 2} and len(client.asked) == 1
    with pytest.raises(Blocked):
        geocode.Nominatim(client).ask(records[0])


def test_answers_from_older_rules_are_asked_again(tmp_path, monkeypatch, register):
    monkeypatch.setattr(geocode, "download", lambda *a: None)
    monkeypatch.setattr(geocode, "Register", lambda path: register)
    monkeypatch.setattr(geocode.time, "sleep", lambda s: None)
    client, records = Json(lambda url: (200, [HIT])), [at("Rua Nova, 40", "Icaraí", "Niterói")]
    geocode.attach(records, client, tmp_path)
    monkeypatch.setattr(geocode, "RULES", geocode.RULES + 1)
    geocode.attach(records, client, tmp_path)
    assert len(client.asked) == 2


def test_the_citys_map_keeps_what_it_answered_and_minds_the_time(tmp_path):
    def answer(url):
        if "Numero" in url and len([u for u in client.asked if "Numero" in u]) > 1:
            return 500, {}
        return city_map(url)
    client = Json(answer)
    records = [at("Rua Nova, 40", "Tijuca") for _ in range(30)]
    found = geocode.CityMap(client, tmp_path).find(records, lambda: False)
    assert len(found) == 20 and all(found.values())
    quiet = Json(city_map)
    with pytest.raises(geocode.OutOfTime):
        geocode.CityMap(quiet, tmp_path / "new").find(records, lambda: True)
    assert not quiet.asked


def test_every_town_has_a_code():
    from screener.geo import CITIES
    assert set(geocode.MUNICIPIOS.values()) == CITIES


class Stream:
    """httpx.stream for a zipped register."""

    def __init__(self, data):
        self.data = data

    def __call__(self, *args, **kw):
        return self

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def raise_for_status(self):
        pass

    def iter_bytes(self, size):
        yield from (self.data[i:i + 50] for i in range(0, len(self.data), 50))


class Open:
    def _check(self, url):
        pass


def zipped():
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        z.writestr("33_RJ.csv", "\n".join(";".join(r) for r in [HEAD, *ROWS]))
    return out.getvalue()


def test_a_stopped_download_or_index_leaves_nothing_behind(tmp_path, monkeypatch):
    monkeypatch.setattr(geocode.httpx, "stream", Stream(zipped()))
    calls = []
    for limit in (3, -(-len(zipped()) // 50)):  # out of time while downloading, then while indexing
        calls.clear()
        with pytest.raises(geocode.OutOfTime):
            geocode.download(Open(), tmp_path, lambda: calls.append(1) or len(calls) > limit)
        assert not list(tmp_path.iterdir())
    (tmp_path / "cnefe-rj-v0.sqlite").write_bytes(b"old")
    path = geocode.download(Open(), tmp_path)
    assert list(tmp_path.iterdir()) == [path] and geocode.Register(path).find(at("Rua Um, 5", "Cosmos"))


def test_the_download_counts_against_the_time_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(geocode.httpx, "stream", Stream(zipped()))
    client = Open()
    with pytest.raises(geocode.OutOfTime):
        geocode.attach([at("Rua Um, 5", "Cosmos")], client, tmp_path, seconds=0)
    assert not list((tmp_path / "cnefe").iterdir())


def test_the_workflow_keeps_this_version_of_the_index():
    workflow = Path(__file__).parents[3] / ".github/workflows/leiloes-refresh.yml"
    assert workflow.read_text(encoding="utf-8").count(f"key: leiloes-cnefe-v{geocode.VERSION}\n") == 2


def doors(*spots, place="CENTRO"):
    """(number, metres north) as the register gives them."""
    return [(n, geocode.text.norm(place), "", -22.9 + m / 111_320, -43.2) for n, m in spots]


def test_the_number_must_stand_where_the_close_numbers_do():
    street = doors((90, 0), (96, 20), (100, 30), (104, 45), (110, 60))
    assert geocode._confirmed(street, 100)["precision"] == "numero"
    # One of two spots stands among its neighbours; the other is a slip of the register.
    twice = geocode._confirmed([*street, *doors((100, 900))], 100)
    assert abs(twice["lat"] - street[2][3]) < 1e-4
    # A street numbered twice proves neither.
    assert geocode._confirmed([*street, *doors(*((n, m + 900) for n, m in ((90, 0), (96, 20), (100, 30), (110, 60))))], 100) is None
    assert geocode._confirmed(doors((90, 0), (100, 30)), 100) is None  # one neighbour is no proof
    assert geocode._confirmed(street, 101) is None


def test_a_long_street_is_followed_past_the_stated_neighbourhood(register):
    door = register.along(at("Rua Comprida, 1010", "Paciência"))
    assert door is None  # the register has no close number there to confirm it
    rows = [HEAD, *[["3304557", "", "NORTE" if n < 300 else "SUL", "RUA", "", "RETA", str(n), str(-22.9 - n / 1e5), "-43.6", "1"]
                    for n in range(10, 900, 10)],
            *[["3304557", "", "LESTE", "RUA", "", "RETA", str(n), "-22.8", str(-43.3 - n / 1e5), "1"] for n in range(500, 900, 10)]]
    path = Path(register.db.execute("PRAGMA database_list").fetchone()[2]).with_name("reta.sqlite")
    geocode.build(iter(rows), path)
    other = geocode.Register(path)
    assert other.along(at("Rua Reta, 200", "Norte"))["precision"] == "numero"
    # Another street of this name in the town: 600 is too far from the stated neighbourhood to tell which one it is.
    assert other.along(at("Rua Reta, 600", "Norte")) is None
    assert other.along(at("Rua Reta, 200", "")) is None


def test_the_citys_doors_close_in_number_must_be_close_on_the_ground():
    def d(n, m):
        return n, -22.9 + m / 111_320, -43.2
    assert geocode._nearest([d(265, 0), d(261, 500), d(271, 510)], 265)["precision"] == geocode.CONFLICT
    assert geocode._nearest([d(265, 0), d(261, 20), d(271, 510)], 265)["precision"] == "numero"
    assert geocode._nearest([d(200, 0), d(280, 90)], 240)["precision"] == "proximo"
    assert geocode._nearest([d(200, 0), d(280, 400)], 240) is None
    assert geocode._nearest([d(200, 0)], 240) is None  # past the last door


def test_a_new_short_street_without_doors_is_placed_on_its_line(tmp_path):
    numbered = [False]

    def answer(url):
        if "Numero" in url:
            return 200, {"features": [{"attributes": {"cl": "000001"}}] if numbered[0] and "outStatistics" in url else []}
        if "completo" in url:
            return city_map(url)
        long = 0.0005
        return 200, {"features": [] if "cod_trecho+%3E+0" not in url else [
            {"attributes": {"cod_trecho": 1, "cl": c}, "geometry": {"paths": [[[-43.2, -22.9], [-43.2, -22.9 + long]]]}}
            for c in ("000001",) if c in url]}
    found = geocode.CityMap(Json(answer), tmp_path).find([at("Rua Nova, 40", "Tijuca"), at("Rua Nova, S/N", "Tijuca")], lambda: False)
    assert [f["precision"] for f in found.values()] == ["rua", "rua"] and found[0]["here"]
    numbered[0] = True  # the street has doors, and none near this number
    found = geocode.CityMap(Json(answer), tmp_path).find([at("Rua Nova, 40", "Tijuca"), at("Rua Nova, S/N", "Tijuca")], lambda: False)
    assert found[0] is None and found[1]["precision"] == "rua"
    assert geocode._short([(-22.9, -43.2), (-22.92, -43.2)]) is None and geocode._short([]) is None


def test_the_citys_street_may_run_far_but_not_to_another_part_of_town(register):
    far = {"lat": -22.95, "lon": -43.65, "precision": "numero", "source": "rio"}
    record = at("Rua Comprida, 5000", "Paciência")
    assert register.fits(record, far | {"here": True}) and not register.fits(record, far | {"here": False})
    assert not register.fits(record | {"cep": "23500-005"}, far | {"here": True})


@pytest.mark.parametrize("address,names", [
    ("RUA LOLITA RODRIGUES (ANTIGA RUA PROJETADA 2), N. 285", ["rua lolita rodrigues 285", "rua projetada 285"]),
    ("RUA DOUTOR ALBERT SABIN ANTIGA RUA PROJETADA A, N. SN", ["rua dr albert sabin ", "rua projetada a "]),
    ("Rua 14 de Agosto (atual Rua Marco Antônio Chagas), nº 307, Lot", ["rua 14 agosto 307", "rua marco antonio chagas 307"]),
    ("RUA DALVA RAPOSO N. 415 APTO. 511, BL 01", ["rua dalva raposo 415"]),
    ("RUA PROJETADA 2 PAA 12622, N. 285", ["rua projetada 285"]),
    ("RUA DO SENADO 230 - APTO 620", ["rua senado 230"]),
    ("Rua do Antigo Porto, 8", ["rua antigo porto 8"]),
    ("Lote 5", [" "]), ("", [" "]),
])
def test_each_name_a_street_has_had_can_find_it(address, names):
    found = [f"{geocode.streets.of_address(a)} {geocode.streets.number_of(a)}" for a in geocode.names_in(address)]
    assert found == names


def test_a_city_that_contradicts_itself_takes_the_guess_away(register):
    clash = {"lat": -22.9, "lon": -43.64, "precision": geocode.CONFLICT, "source": "rio"}
    guess, sure = (at("Rua Gêmea, 40", "Paciência", geo={"lat": -22.9, "lon": -43.64, "precision": p, "source": "cnefe"})
                   for p in ("proximo", "numero"))
    for r in (guess, sure):
        geocode._improve(r, clash, register)
    assert guess["geo"]["precision"] == "bairro" and sure["geo"]["precision"] == "numero"


def test_a_piece_of_a_long_road_is_not_a_short_street(register):
    found = {"lat": -22.905, "lon": -43.65, "precision": "rua", "source": "nominatim"}
    r = at("Rua Comprida, 5000", "Paciência")
    geocode._improve(r, found, register)
    assert "geo" not in r and register.long(r, found)
    assert not register.long(at("Rua Curta, S/N", "Centro", "Niterói"), {"lat": -22.8935, "lon": -43.12})


def test_the_two_registers_of_rio_are_compared(register):
    class City:
        def __init__(self, spot):
            self.spot, self.asked = spot, 0

        def second(self, records, expired):
            self.asked += len(records)
            return dict.fromkeys(range(len(records)), self.spot)

    def r():
        return at("Rua Gêmea, 290", "Paciência", geo={"lat": -22.9029, "lon": -43.64, "precision": "numero", "source": "cnefe"})
    near, far, kept, one = City([-22.9030, -43.6401]), City([-22.92, -43.64]), {}, [r(), r()]
    geocode._compare(one, register, near, kept, 0, lambda: False)
    assert [x["geo"]["door"] for x in one] == [[-22.903, -43.6401]] * 2 and near.asked == 1
    geocode._compare([r()], register, near, kept, 0, lambda: False)
    assert near.asked == 1
    lost = r()
    geocode._compare([lost], register, far, {}, 0, lambda: False)
    assert lost["geo"]["precision"] == "bairro"


def test_bras_and_braz_are_one_name():
    assert geocode._spellings("rua braz cubas") == ["rua braz cubas", "rua bras cubas"]
    assert geocode._spellings("rua bras pina") == ["rua bras pina", "rua braz pina"]


def test_a_failing_city_service_does_not_bring_back_a_known_contradiction(register, tmp_path):
    def down(url):
        raise ConnectionError
    known, new = (at(f"Rua Gêmea, {n}", "Paciência", geo={"lat": -22.9029, "lon": -43.64, "precision": "numero", "source": "cnefe"})
                  for n in (290, 280))
    kept = {"porta" + geocode._address_key(known): {"asked": 0, "v": geocode.RIO_RULES, "door": [-22.92, -43.64]}}
    for streets_known in (False, True):  # the list of streets fails, then only the doors do
        city = geocode.CityMap(Json(down), tmp_path)
        city._names = {"rua gemea": [["000001", "paciencia"]]} if streets_known else None
        one = [dict(known), dict(new)]
        geocode._compare(one, register, city, kept, 0, lambda: False)
        assert [r["geo"]["precision"] for r in one] == ["bairro", "numero"] and len(kept) == 1
