"""Facts reach the listing from each document, say where they came from, and survive a source that fails."""
from screener import documents, export, fields
from screener.models import Listing


def flat(**kw):
    return Listing("s", "u", "", kind="apartamento", **({"address": "Rua das Acácias, 50"} | kw))


def test_certificate_gives_year_but_owners_history_gives_no_rooms():
    x = flat()
    text = ("Matrícula 1234. IMÓVEL: apartamento 301 da Rua das Acácias, 50. PROPRIETÁRIO: Fulano. "
            "AV-2: construção concluída, habite-se concedido em 10/05/1998. R-3: outro imóvel com 4 banheiros.")
    documents.apply(x, documents.from_matricula(text, x), "matricula")
    assert (x.built, x.origin["built"], x.bathrooms) == (1998, "matricula", None)


def test_notice_fills_only_what_the_ad_left_out():
    x = flat(bathrooms=1)
    text = "Apartamento 301 da Rua das Acácias, 50, com 2 quartos, 2 banheiros, construído em 1975. Lance mínimo R$ 100.000,00."
    documents.apply(x, documents.from_edital(text, x), "edital")
    assert (x.bathrooms, x.built, x.origin["built"]) == (1, 1975, "edital")
    assert "bathrooms" not in x.origin


def test_suites_join_bedrooms_the_page_already_gave():
    assert fields.fill(flat(bedrooms=3), "Três quartos (um suíte), sala").suites == 1
    assert fields.fill(flat(bedrooms=2), "4 quartos, sendo 3 suítes").suites is None  # another unit's
    assert fields.fill(flat(), "6 dormitórios, sendo 4 luxuosas suítes").suites == 4
    assert fields.fill(flat(), "6 quartos (sendo um deles suíte)").suites == 1


def test_parking_said_without_a_number():
    assert fields.parking("2 QTS + VAGA") == 1
    assert fields.parking("quarto, sala e vaga de garagem") == 1
    assert fields.parking("a.serv, WC, sl, cozinha,1 vaga de garagem") == 1
    assert fields.parking("Vagas de garagem: 2 (conforme matrícula)") == 2
    assert fields.parking("portaria e vaga para visitantes") is None
    assert fields.parking("Apartamento sem elevador e vaga de garagem") is None
    assert fields.parking("imóvel não possui depósito e vaga de garagem") is None
    assert fields.parking("o condomínio tem 84 apartamentos. Vagas: 84") is None


def test_a_value_kept_from_a_failed_source_keeps_its_origin(tmp_path):
    import json
    today = "2026-12-20 10:00"
    source = lambda n: {"name": n, "url": f"https://{n}.example/1", "date_1": "2027-01-10", "price_1": 100}  # noqa: E731
    base = {"id": "a", "kind": "apartamento", "sale": "leilao", "city": "Rio de Janeiro", "matricula": "77",
            "rounds": [{"n": 1, "date": "2027-01-10", "min": 100}], "price": 100}
    old = base | {"sources": [source("A"), source("B")], "built": 1998, "suites": 1, "floor": "3º andar",
                  "origin": {"built": "matricula", "floor": "edital"}, "first_seen": "2026-12-01"}
    new = base | {"sources": [source("A")], "floor": "3º andar"}
    (tmp_path / export.OPEN).write_text(json.dumps({"listings": [old]}))
    (tmp_path / export.COVERAGE).write_text(json.dumps({"updated": "2026-12-19T10:00", "sources": [
        {"name": "B", "last_ok": "2026-12-19"}]}))
    status = {"A": {"ok": True, "count": 1, "note": ""}, "B": {"ok": False, "count": 0, "note": "x", "last_ok": "2026-12-19"}}
    opened, _ = export.assemble([new], [], tmp_path, status, today)
    assert (opened[0]["built"], opened[0]["suites"]) == (1998, 1)
    assert opened[0]["origin"] == {"built": "matricula"}  # today's own floor came from the ad


def test_facts_do_not_raise_a_sources_rank():
    """The tie between equal sources goes to the fuller one; reading more facts must not decide whose address is shown."""
    from screener import dedupe
    common = dict(kind="casa", city="Rio de Janeiro", price_1=900000.0, date_1="2099-01-10 10:00")
    numbered = Listing("a", "https://a.example/1", "Casa", address="Rua das Acácias, 50", area_total=200.0, **common)
    vague = Listing("b", "https://b.example/2", "Casa", address="Rua das Acácias", **common)
    before = dedupe.merge([numbered, vague])[0]["address"]
    vague.bathrooms, vague.floor, vague.condo_fee, vague.iptu, vague.built, vague.apparent_age = 3, "térreo", 900.0, 4000.0, 1990, 20
    vague.origin["built"] = "edital"
    assert dedupe._facts(vague) == dedupe._facts(Listing("b", "https://b.example/2", "Casa", address="Rua das Acácias", **common))
    merged = dedupe.merge([numbered, vague])[0]
    assert merged["address"] == before == "Rua das Acácias, 50"
    assert (merged["bathrooms"], merged["built"]) == (3, 1990)
