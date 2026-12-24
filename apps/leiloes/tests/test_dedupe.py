"""Cases taken from real listings (addresses, values and dates only)."""
import pytest

from screener.dedupe import clean_address, dedupe, groups, leftovers, street_number, units
from screener.models import Listing

NOW = "2026-12-23 10:00"
SIND, PORTELLA, RYMER, CAIXA = "Sindicato dos Leiloeiros RJ", "Portella Leilões", "Rymer Leilões", "Caixa"
_n = 0


def listing(source, address, **kw):
    global _n
    _n += 1
    kw.setdefault("city", "Rio de Janeiro")
    return Listing(source, kw.pop("url", f"https://example.com/{_n}"), kw.pop("title", address), address=address, **kw)


def sizes(*listings):
    return sorted(len(g) for g in groups(list(listings)))


@pytest.mark.parametrize("address,expected", [
    ("Av. Lúcio Costa, nº 4600", ("lucio costa", "4600")),
    ("Avenida Lucio Costa, 4.600", ("lucio costa", "4600")),
    ("R. Ernani Vasconcellos, n. 115", ("ernani vasconcelos", "115")),
    ("RUA CAMPO GRANDE, N. 3740, Apto 301, BL 05", ("campo grande", "3740")),
    ("AV. GAL FELICÍSSIMO CARDOSO, 835, 2 VAGAS", ("felicisimo cardoso", "835")),
    ("ESTRADA DE SAO VICENTE, N. SN, Apto ., UNID 12", ("sao vicente", "")),
    ("RUA 04 ANTIGA 03, N. SN, LT 210", ("04 antiga 03", "")),
    ("Rua Marechal Mascarenhas de Morais, número 124", ("mascarenhas morais", "124")),
    ("Rua Dina Sfat (Atriz), nº 50 - Casa 02", ("dina sfat", "50")),
    ("APARTAMENTO NO LEBLON", ("", "")),
])
def test_street_number(address, expected):
    assert street_number(address) == expected


@pytest.mark.parametrize("address,expected", [
    ("Rua X, nº 180 - Bloco 02 - Apto 1610", {"apt": "1610", "block": "2"}),
    ("RUA DO CONTORNO, N. 276, CS 104 QD 38 LT 14", {"casa": "104", "quadra": "38", "lot": "14"}),
    ("APARTAMENTO 83 m², AV. X, 835, 2 VAGAS", {}),
    ("Apartamento com 3 quartos, Rua X, 10", {}),
    ("Rua X, 2, sala 1.407", {"apt": "1407"}),
])
def test_units(address, expected):
    assert units(Listing("s", "u", "t", address=address)) == expected


def test_auction_lot_number_in_a_title_is_not_a_land_lot():
    assert units(Listing("s", "u", "Apartamento na Tijuca - Lote 8", address="Rua X, 1")) == {}


def test_notice_and_auctioneer_merge_and_the_auctioneer_wins():
    street = "Rua Coronel Paulo Malta Rezende, nº 180"
    a = listing(PORTELLA, f"{street} - Bloco 02 - Apto 1610", appraisal=700_000, price_1=700_000,
                price_2=350_000, date_1="2027-02-22 12:20", date_2="2027-02-24 12:20", kind="apartamento")
    b = listing(SIND, street, date_1="2027-02-22 12:20", date_2="2027-02-24", kind="apartamento",
                description="Apartamento nº 1610 do bloco 02")
    [record], past = dedupe([b, a], NOW)
    assert past == []
    assert [s["name"] for s in record["sources"]] == [PORTELLA, SIND]
    assert record["address"] == f"{street} - Bloco 02 - Apto 1610"
    assert (record["price"], record["price_round"], record["appraisal"]) == (350_000, 2, 700_000)
    assert "flags" not in record and "description" not in record


def test_two_apartments_of_one_case_in_one_building_stay_apart():
    case = "0024145-22.2013.8.19.0209"
    a = listing(SIND, "Avenida Lucio Costa, nº 4600", title="APARTAMENTO 175M² EDIFÍCIO WATERWAYS",
                case_number=case, date_1="2027-01-11 13:00", kind="apartamento")
    b = listing(SIND, "Avenida Lucio Costa, nº 4600", title="APARTAMENTO 128M² SAINT TROPE",
                case_number=case, date_1="2027-01-11 13:00", kind="apartamento")
    assert sizes(a, b) == [1, 1]


def test_correction_to_a_notice_merges():
    case = "Processo nº 0007812-96.1997.8.19.0001"
    a = listing(SIND, "Rua Aldo Bonadei, 47", title="COBERTURA com aproximadamente 326m2", description=case,
                date_1="2027-01-11 14:30", date_2="2027-01-18")
    b = listing(SIND, "Rua Aldo Bonadei, 47", title="ADITAMENTO – COBERTURA", description=case,
                date_1="2027-01-18")
    assert sizes(a, b) == [2]


def test_caixa_units_never_merge_even_when_identical():
    same = dict(city="Araruama", appraisal=140_000, price_1=62_579.77, area_private=190, kind="casa")
    rows = [listing(CAIXA, "ESTRADA DE SAO VICENTE, N. 5, UNID 12", **same),
            listing(CAIXA, "ESTRADA DE SAO VICENTE, N. 5, UNID 13", **same),
            listing(CAIXA, "ESTRADA DE SAO VICENTE, N. 5", **same),
            listing(CAIXA, "ESTRADA DE SAO VICENTE, N. 5", **same)]
    assert sizes(*rows) == [1, 1, 1, 1]


def test_a_listing_without_a_unit_that_fits_two_units_joins_neither():
    same = dict(appraisal=500_000, area_private=60)
    a = listing(PORTELLA, "Rua A, 10, apto 101", **same)
    b = listing(PORTELLA, "Rua A, 10, apto 102", **same)
    c = listing(RYMER, "Rua A, 10", **same)
    assert sizes(a, b, c) == [1, 1, 1]


def test_without_units_it_takes_area_and_appraisal():
    a = listing(PORTELLA, "Rua A, 10", appraisal=500_000, price_1=500_000)
    b = listing(RYMER, "Rua A, 10", appraisal=500_000, price_1=500_000)
    assert sizes(a, b) == [1, 1]
    a.area_private = b.area_private = 80
    assert sizes(a, b) == [2]


def test_matricula_merges_within_a_city_and_office_only():
    a = listing(PORTELLA, "Rua A, 10", matricula="35.961", cartorio="2º RI")
    b = listing(RYMER, "R. A, 10", matricula="35961", cartorio="2º Ofício")
    assert sizes(a, b) == [2]
    b.cartorio = "9º RI"
    assert sizes(a, b) == [1, 1]
    b.cartorio, b.city = "2º RI", "Niterói"
    assert sizes(a, b) == [1, 1]
    b.city, b.address, b.cartorio = "Rio de Janeiro", "Rua B, 99", ""
    assert sizes(a, b) == [1, 1]


def test_same_url_from_two_sources_merges():
    url = "https://www.megaleiloes.com.br/x"
    assert sizes(listing("Mega Leilões", "Av. Y, 5", url=url), listing("Portal Zuk", "Av. Y, 5", url=url)) == [2]


def test_one_lot_published_twice_on_one_site_merges():
    a = listing(SIND, "Rua Medina, nº 226", title="APARTAMENTO 401", date_1="2027-01-14 13:00")
    b = listing(SIND, "Rua Medina, nº 226", title="APTO 401 NO MÉIER", date_1="2027-01-14 13:00")
    assert sizes(a, b) == [2]


def test_disagreement_is_flagged_and_the_original_source_kept():
    a = listing(PORTELLA, "Rua Paula Freitas, nº 32 - Apto 203", appraisal=300_000, price_1=300_000,
                area_private=50, date_1="2027-01-15 12:00")
    b = listing(SIND, "Rua Paula Freitas, nº 32, apto 203", appraisal=360_000, price_1=300_000, area_private=53,
                date_1="2027-01-15 12:00")
    [record], _ = dedupe([b, a], NOW)
    assert (record["appraisal"], record["area_private"]) == (300_000, 50)
    assert record["flags"] == ["area_divergente", "preco_divergente"]


def test_finished_and_closed_listings_go_to_the_past():
    old = listing(PORTELLA, "Rua A, 1", price_1=10, date_1="2026-12-01 12:00")
    closed = listing(RYMER, "Rua B, 2", price_1=10, date_1="2027-03-01 12:00", closed=True)
    reprint = listing(SIND, "Rua B, 2", price_1=10, date_1="2027-03-01 12:00", url=closed.url)
    opened, past = dedupe([old, closed, reprint], NOW)
    assert opened == [] and len(past) == 2


def test_nothing_personal_or_unsafe_is_published():
    x = listing(SIND, "Rua A, 1, espólio de Fulano de Tal CPF 123.456.789-09", edital_url="javascript:alert(1)",
                photos=["data:image/png;base64,x", "https://example.com/p.jpg"], description="CPF 123.456.789-09")
    [record], _ = dedupe([x], NOW)
    assert record["address"] == "Rua A, 1"
    assert "edital_url" not in record and record["photos"] == ["https://example.com/p.jpg"]
    assert "123.456" not in str(record) and "Fulano" not in str(record)
    assert clean_address("Rua A, 1 12345678909") == "Rua A, 1"


def test_notice_that_reprints_the_headline_merges_without_an_appraisal():
    a = listing(RYMER, "Rua São Francisco Xavier, nº 957", title="Imóvel com 740m² de área edificada no Maracanã",
                appraisal=3_132_356.6, kind="casa")
    b = listing(SIND, "", title="Imóvel com 740m² de área edificada na Rua São Francisco Xavier, nº 957, Maracanã")
    b.address = b.title
    assert sizes(a, b) == [2]
    b.title = b.address = "Loja com 740m² na Rua São Francisco Xavier, nº 957"
    assert sizes(a, b) == [1, 1]


def test_bare_unit_after_the_number_and_a_wrong_neighbourhood():
    a = listing(RYMER, "Rua Correa Dutra, nº 99, 803, Flamengo", title="Unidade com 39m² no Centro Comercial",
                neighbourhood="Flamengo", appraisal=390_000)
    b = listing(SIND, "Rua Correa Dutra, nº 99", neighbourhood="Centro",
                title="Unidade com 39m² na Rua Correa Dutra, nº 99, 803, Centro Comercial")
    assert units(a) == units(b) == {"apt": "803"}
    assert sizes(a, b) == [2]


def test_a_bare_notice_joins_the_one_lot_announced_for_that_day():
    a = listing(PORTELLA, "Rua São Braz, nº 130 - Casa 27", date_1="2027-02-23 12:10", appraisal=432_000)
    b = listing(SIND, "Rua São Braz, nº 130", date_1="2027-02-23 12:10")
    assert sizes(a, b) == [2]
    other = listing(PORTELLA, "Rua São Braz, nº 130 - Casa 28", date_1="2027-02-23 12:10", appraisal=432_000)
    assert sizes(a, b, other) == [1, 1, 1]


def test_a_notice_never_chains_two_lots_of_one_auctioneer():
    lots = [listing("Mega Leilões", "Estrada do Dendê, 101", date_1=f"2027-01-20 14:0{n}", price_1=239_000)
            for n in (1, 2)]
    notice = listing(SIND, "Estrada do Dendê, 101", date_1="2027-01-20")
    assert sizes(*lots, notice) == [1, 1, 1]


SINDICATO_CASE = "0126944-51.2014.8.19.0002"


def test_unit_cut_at_the_thousands_dot():
    common = dict(city="Niterói", case_number=SINDICATO_CASE, area_total=72, price_1=320_000)
    a = listing(SIND, "Rua Dr. Luiz Palmier nº. 1.001, Bloco 01 – Apto 1", date_1="2027-02-25 12:00", **common)
    b = listing("Gustavo Lourenço", "Rua Dr. Luiz Palmier, 1001, bloco 1, apartamento 1007, Barreto",
                date_1="2027-02-25 12:20", **common)
    assert sizes(a, b) == [2]
    a.address = "Rua Dr. Luiz Palmier nº. 1.001, Apto 1, Bloco 01"  # written out: really apartment 1
    assert sizes(a, b) == [1, 1]


def test_number_followed_by_a_dash_and_the_unit():
    assert street_number("RUA MARQUES DE ABRANTES 219 – APARTAMENTO 502") == ("abrantes", "219")
    a = listing(SIND, "RUA MARQUES DE ABRANTES 219 – APARTAMENTO 502", area_total=121, date_1="2027-02-15 12:00")
    b = listing("Gustavo Lourenço", "Rua Marquês de Abrantes, 219, apartamento 502", area_total=121,
                date_1="2027-02-15 12:20")
    assert sizes(a, b) == [2]


def test_one_matricula_and_case_outweigh_a_wrong_city():
    common = dict(matricula="42485", case_number="0037074-19.2019.8.19.0002", area_private=58.8, kind="apartamento")
    address = "Travessa Uriscina Vargas, nº 237 - Lote 61 - Bloco D - Apto 404"
    a = listing(PORTELLA, address, city="São Gonçalo", **common)
    b = listing(SIND, address, city="Niterói", **common)
    [record], _ = dedupe([a, b], NOW)
    assert record["city"] == "São Gonçalo" and len(record["sources"]) == 2


def test_parcelling_plan_number_identifies_land_without_a_street():
    common = dict(appraisal=8_000_000, price_1=4_000_000, date_1="2027-02-18 23:59", kind="terreno")
    a = listing("De Paula Leilões", "TERRENO APROXIMADAMENTE 148.000m2 (PAL 49.270) CAMPO GRANDE",
                area_land=148_000, **common)
    b = listing(RYMER, "Lote 01, do PAL 49.270, da Avenida Brasil", area_land=147_478.65, **common)
    assert sizes(a, b) == [2]
    b.area_land = 20_000
    assert sizes(a, b) == [1, 1]


def test_another_matricula_or_area_keeps_two_lots_apart():
    common = dict(price_1=600_000, date_1="2027-01-20 14:00", kind="terreno", area_total=149.69, cartorio="9º RI")
    a = listing("Mega Leilões", "Avenida Projetada D, 186", complement="Lote 06", matricula="487415", **common)
    b = listing("Mega Leilões", "Avenida Projetada D, 186", complement="Lote 06", matricula="487424", **common)
    assert sizes(a, b) == [1, 1]
    a.matricula = b.matricula = ""
    a.area_private, b.area_private = 20, 29
    assert sizes(a, b) == [1, 1]


def test_another_case_number_vetoes_unless_unit_or_matricula_agree():
    a = listing("Leilão Brasil", "Avenida Presidente Vargas, 509", appraisal=200_000,
                case_number="0066961-85.2018.8.19.0001")
    b = listing("Portella Leilões", "Avenida Presidente Vargas, 509", appraisal=200_000, area_total=30,
                case_number="0066996-45.2018.8.19.0001")
    a.area_total = 30
    assert sizes(a, b) == [1, 1]
    a.matricula = b.matricula = "23575"
    assert sizes(a, b) == [2]


def test_the_open_lot_sets_price_and_date_over_one_that_had_its_auction():
    common = dict(matricula="17780", city="Teresópolis", kind="casa")
    ended = [listing("Portal Zuk", "Estrada Dinamarca, 161", url=f"https://www.portalzuk.com.br/a/{n}",
                     price_1=1_500_000, sale="venda_direta", direct_sale=1, **common) for n in (1, 2)]
    on = listing("Portal Zuk", "Estrada Dinamarca, 161", url="https://www.portalzuk.com.br/a/3",
                 price_1=974_334, date_1="2027-01-21 09:21", sale="leilao", **common)
    [record], _ = dedupe([*ended, on], NOW)
    assert (record["price"], record["sale"]) == (974_334, "leilao")
    assert record["rounds"] == [{"n": 1, "date": "2027-01-21 09:21", "min": 974_334}]


def test_self_check_reports_what_is_left():
    def row(i, **kw):
        return {"id": i, "sources": [{"name": RYMER, "url": f"https://example.com/{i}"}], **kw}

    records = [row("a", address="Rua A, 10, apto 1", city="Niterói"), row("b", address="R. A, 10, apto 1", city="Niterói"),
               row("c", address="Rua A, 10, apto 2", city="Niterói"), row("d", matricula="5", city="Niterói"),
               row("e", matricula="5", city="Niterói")]
    assert leftovers(records) == [("a", "b", "unidade"), ("d", "e", "matrícula")]


@pytest.mark.parametrize("complement,expected", [
    ("Apto 501, TORRE T3, LT 02", {"apt": "501", "block": "3", "lot": "2"}),
    ("Apto 508, T 04 LT 02", {"apt": "508", "block": "4", "lot": "2"}),
    ("Apto 301, BL 05A", {"apt": "301", "block": "5a"}),
    ("Apto 2A41, BL02", {"apt": "2a41", "block": "2"}),
    ("CS08 QD 67 LT1", {"casa": "8", "quadra": "67", "lot": "1"}),
])
def test_units_as_caixa_writes_them(complement, expected):
    assert units(Listing("s", "u", "t", address="Rua X, 1", complement=complement)) == expected


def test_a_shared_land_lot_does_not_make_a_house_and_a_flat_one_property():
    a = listing(PORTELLA, "Rua Quatro, 167", complement="CS 03, LT 10", appraisal=136_600, area_total=42.5)
    b = listing(RYMER, "Rua Quatro, 167", complement="Apto 103, LT 10", appraisal=175_000, area_total=42.5)
    assert sizes(a, b) == [1, 1]


def test_two_items_of_one_notice_stay_apart():
    url = "https://example.com/terreno-em-itaborai/"
    a, b = (listing(SIND, "Rua Haddock Lobo, 72", url=url + f"#{n}", date_1="2027-01-24 11:00",
                    case_number="0915759-12.2023.8.19.0001") for n in (1, 2))
    assert sizes(a, b) == [1, 1]


def test_an_auctioneers_photos_come_before_the_banks_view_of_the_building():
    bank, unit = "https://venda-imoveis.caixa.gov.br/fotos/F1.jpg", "https://a.example/sala.jpg"
    same = dict(bank_ref="1", price_1=100000.0, city="Rio de Janeiro")
    [record], _ = dedupe([listing("Caixa", "Rua Um, 10", photos=[bank], **same),
                          listing("PW Leilões", "Rua Um, 10", photos=[unit], **same)], "2026-12-23 12:00")
    assert record["photos"] == [unit, bank]


@pytest.mark.parametrize("one,other,merged", [
    (dict(address="Rua Jupati, 1", matricula="188235"), dict(address="Rua Jupati, 81", matricula="188235"), 1),
    (dict(address="Estrada da Cambota, 275 - Apto 103", matricula="14234", area_private=105.04),
     dict(address="Estrada da Cambota, 275 - Apto 103", matricula="9439", area_private=105.04), 1),
    (dict(address="Estrada da Cambota, 275 - Apto 103", matricula="14234", area_private=105.04),
     dict(address="Estrada da Cambota, 275 - Apto 104", matricula="9439", area_private=105.04), 2),
    (dict(address="Rua Jupati, 1", matricula="188235"), dict(address="Rua Jupati, 81", matricula="188236"), 2),
    (dict(address="Rua Jupati, 1", matricula="188235", kind="apartamento"),
     dict(address="Rua Jupati, 81", matricula="188235", kind="garagem"), 2),
    (dict(address="Estrada da Cambota, 275 - Bloco 2 Apto 103", matricula="14234", area_private=105.04),
     dict(address="Estrada da Cambota, 275 - Apto 103", matricula="9439", area_private=105.04), 2),
])
def test_one_mistyped_detail_does_not_split_a_property(one, other, merged):
    same = dict(city="Rio de Janeiro", price_1=298400.0, direct_sale=1)
    records, _ = dedupe([listing("LeilãoVip", **one, **same), listing("D1Lance", **other, **same)], NOW)
    assert len(records) == merged


def test_terms_of_sale_all_come_from_the_offer_with_the_soonest_round():
    street = "Avenida das Amostras, 3555, Loja 101"
    a = listing("Rafael Coutinho", street, matricula="1000", appraisal=600_000, modality="extrajudicial",
                price_1=600_000, price_2=450_000, date_1="2026-12-14 08:00", date_2="2027-01-14 08:00")
    b = listing("Grupo Lance", street, matricula="1000", price_1=600_000, price_2=300_000,
                date_1="2026-12-28 08:00", date_2="2027-01-27 08:00")
    [record], _ = dedupe([a, b], NOW)
    assert record["rounds"] == [{"n": 1, "date": "2026-12-28 08:00", "min": 600_000},
                                {"n": 2, "date": "2027-01-27 08:00", "min": 450_000}]
    assert (record["price"], record["price_round"]) == (450_000, 2)
    assert (record["appraisal"], record["modality"]) == (600_000, "extrajudicial")  # from the same sale
    assert record["sources"][0]["name"] == "Grupo Lance"
    assert "data_divergente" in record["flags"]


def test_two_court_cases_on_one_matricula_are_one_property_with_one_cases_terms():
    street = "Rua das Amostras, 79"
    late = listing("Paulo Botelho", street, matricula="2000", appraisal=4_500_000,
                   case_number="0101631-25.2017.5.01.0038", price_1=4_500_000, price_2=2_250_000,
                   date_1="2027-02-22 11:00", date_2="2027-02-23 11:00")
    soon = listing("MV Leilões", street, matricula="2000", appraisal=4_500_000,
                   case_number="0100513-88.2023.5.01.0010", price_1=4_500_000, price_2=1_800_000,
                   date_1="2027-02-15 11:00", date_2="2027-02-16 11:00")
    [record], _ = dedupe([late, soon], NOW)
    assert record["case_number"] == soon.case_number and record["price"] == 1_800_000
    assert record["sources"][0]["name"] == "MV Leilões"


def test_same_price_twins_under_two_court_cases_are_not_excused_from_the_case_rule():
    kw = {"matricula": "", "price_1": 300_000.0, "date_1": "2027-01-10 10:00", "area_private": 60.0}
    a = listing("Portella Leilões", "Rua das Amostras, 10", case_number="0101631-25.2017.5.01.0038", **kw)
    b = listing("Rymer Leilões", "Rua das Amostras, 12", case_number="0100513-88.2023.5.01.0010",
                **(kw | {"matricula": "3000"}))
    a.matricula = "3000"
    assert sizes(a, b) == [1, 1]  # another case, and the house number differs
    b.address = a.address
    assert sizes(a, b) == [2]  # the same matrícula at one address is still one property
    a.matricula = b.matricula = ""
    assert sizes(a, b) == [1, 1]


def test_a_lot_of_several_units_does_not_take_one_unit_s_appraisal_or_area():
    x = listing("Leilão Brasil", "Rua das Amostras, 37", title="Salas comerciais no Rio de Janeiro/RJ",
                appraisal=308_000, price_1=2_521_000, price_2=1_260_500, date_1="2027-01-10 10:00", area_total=300)
    [record], _ = dedupe([x], NOW)
    assert "appraisal" not in record and "area_total" not in record
    assert record["price"] == 1_260_500


def test_kind_of_a_two_storey_home_and_of_a_building_on_land():
    home = listing("Rafael Coutinho", "Rua das Amostras, 66", kind="comercial",
                   description="Prédio de dois pavimentos composto por sala, quatro quartos e cozinha.")
    built = listing("Rymer Leilões", "Rua das Amostras, 330", kind="terreno",
                    title="Imóvel com 1.136m² de terreno e 642m² de área construída")
    records, _ = dedupe([home, built], NOW)
    assert sorted(r["kind"] for r in records) == ["casa", "outro"]


def test_the_sale_s_own_auctioneer_and_notice_go_with_its_terms():
    street = "Rua das Amostras, 79"
    late = listing("Paulo Botelho", street, matricula="2000", auctioneer="Botelho", debt_iptu="comprador",
                   edital_url="https://late.example/e", case_number="0101631-25.2017.5.01.0038",
                   price_1=4_500_000, price_2=2_250_000, date_1="2027-02-22 11:00", date_2="2027-02-23 11:00",
                   description="apartamento", appraisal=4_500_000, bedrooms=2)
    soon = listing("MV Leilões", street, matricula="2000", auctioneer="Kahn", edital_url="https://soon.example/e",
                   case_number="0100513-88.2023.5.01.0010", price_1=4_500_000, price_2=1_800_000,
                   date_1="2027-02-15 11:00", date_2="2027-02-16 11:00")
    [record], _ = dedupe([late, soon], NOW)
    assert (record["auctioneer"], record["edital_url"]) == ("Kahn", "https://soon.example/e")
    assert "debts" not in record


def test_of_ads_for_the_very_same_sale_the_one_with_the_valuation_is_shown():
    terms = dict(price_1=130_000, price_2=65_000, date_1="2027-02-16 13:00", date_2="2027-02-18 13:00", matricula="3000")
    [record], _ = dedupe([listing("Silas e Antunes", "Rua das Amostras, 740", **terms),
                          listing("Sindicato", "Rua das Amostras, 740", appraisal=130_000, **terms)], NOW)
    assert record["appraisal"] == 130_000


def _broker(source, number="1", **kw):
    return listing(source, "Rua das Amostras, 134", city="Rio de Janeiro", kind="comercial", **kw)


def _pgfn(**kw):
    return _broker("Leiloeiro Público", direct_sale=1, price_1=27_500.5, date_1="2026-12-28", **kw)


def _other(**kw):
    return _broker("Rafael Coutinho", price_1=55_001, price_2=27_500.5, date_1="2027-01-04 08:00",
                   date_2="2027-02-04 08:00", **kw)


def test_one_direct_sale_at_two_brokers_is_one_record_with_both_deadlines():
    [record], _ = dedupe([_pgfn(complement="Sala 1322"), _other(complement="Sala 1322")], NOW)
    assert sorted(s["date_1"] for s in record["sources"]) == ["2026-12-28", "2027-01-04 08:00"]
    assert "data_divergente" in record["flags"]


def test_the_matricula_and_price_join_direct_sales_whose_areas_or_unit_letters_differ():
    a = _pgfn(complement="Loja 207-B", matricula="269064", area_total=480)
    b = _other(complement="Loja 207", matricula="269064", area_total=841)
    assert len(dedupe([a, b], NOW)[0]) == 1


@pytest.mark.parametrize("one, two", [
    ({"complement": "Loja 313"}, {"complement": "Loja 314", "matricula": "12814"}),
    ({"complement": "Loja A"}, {"complement": "Loja B"}),
    ({"complement": "Sala 1322"}, {}),
    ({"matricula": "1"}, {"matricula": "2"}),
    ({"case_number": "0101631-25.2017.5.01.0038"}, {"case_number": "0100513-88.2023.5.01.0010"}),
])
def test_direct_sales_stay_apart_without_the_same_unit_matricula_and_case(one, two):
    assert len(dedupe([_pgfn(**one), _other(**two)], NOW)[0]) == 2


def test_a_cent_apart_is_another_sale():
    a, b = _pgfn(complement="Sala 1"), _other(complement="Sala 1")
    b.price_2 = 27_500.51
    assert len(dedupe([a, b], NOW)[0]) == 2


@pytest.mark.parametrize("one, two", [
    ("Vaga 12", "Vaga 13"), ("Grupo 301", "Grupo 302"), ("Sobreloja 201", "Sobreloja 202"), ("Box 5", "Box 6"),
    ("Salas 301", "Salas 302"), ("Sala 101", "Loja 101"), ("Fundos", "Frente"), ("Sobreloja A", "Sobreloja B"),
    ("Quiosque 1", "Quiosque 2"), ("Loja I", "Loja J"), ("Galpão 1", "Galpão 2"), ("Salas 301 e 302", ""),
])
def test_an_address_joins_direct_sales_only_when_both_name_the_same_units(one, two):
    assert len(dedupe([_pgfn(complement=one), _other(complement=two)], NOW)[0]) == 2


def test_a_building_name_and_neighbourhood_are_understood():
    a = _pgfn(complement="Sala 1322, Condomínio Edifício Rio Paraná", neighbourhood="Centro")
    assert len(dedupe([a, _other(complement="Sala 1322", neighbourhood="Centro")], NOW)[0]) == 1


def test_the_higher_minimum_stands_when_ads_of_one_sale_differ():
    stated = listing("Rafael Coutinho", "Rua das Amostras, 1", price_1=600_000, price_2=450_000,
                     date_1="2027-02-01 10:00", date_2="2027-03-01 10:00", matricula="7")
    computed = listing("Grupo Lance", "Rua das Amostras, 1", price_1=600_000, price_2=300_000,
                       date_1="2027-01-28 08:00", date_2="2027-02-27 08:00", matricula="7", modality="judicial")
    [record], _ = dedupe([stated, computed], NOW)
    assert [r["min"] for r in record["rounds"]] == [600_000, 450_000] and record["price"] == 450_000
    assert "preco_divergente" in record["flags"] and record["modality"] == "judicial"
    assert record["sources"][0]["price_2"] == 300_000  # each ad still shows its own figure


def test_modality_and_appraisal_come_from_the_same_sale_only():
    terms = dict(price_1=100_000, date_1="2027-02-01 10:00", matricula="7")
    lead = listing("Silas e Antunes", "Rua das Amostras, 1", case_number="0101631-25.2017.5.01.0038", **terms)
    other = listing("Sindicato", "Rua das Amostras, 1", case_number="0100513-88.2023.5.01.0010", matricula="7",
                    price_1=100_000, date_1="2027-03-01 10:00", appraisal=200_000, modality="judicial")
    [record], _ = dedupe([lead, other], NOW)
    assert "appraisal" not in record and "modality" not in record


def test_an_opening_day_at_one_broker_and_a_deadline_at_another_are_flagged():
    a = _pgfn(complement="Sala 1")
    b = _broker("Portella Leilões", complement="Sala 1", direct_sale=1, price_1=27_500.5, opens="2027-01-01")
    [record], _ = dedupe([a, b], NOW)
    assert "data_divergente" in record["flags"]


def test_the_platform_s_price_of_today_outranks_a_lower_later_round():
    today = _broker("Leiloeiro Público", direct_sale=1, current_price=True, price_1=90_000, matricula="8")
    auction = _broker("Rafael Coutinho", price_1=100_000, price_2=50_000, date_1="2027-01-04 08:00",
                      date_2="2027-02-04 08:00", matricula="8")
    [record], _ = dedupe([today, auction], NOW)
    assert record["price"] == 90_000 and "preco_divergente" in record["flags"]
    assert [r["date"] for r in record["rounds"]] == ["2027-01-04 08:00", "2027-02-04 08:00"]


def test_a_broker_s_date_is_shown_over_the_platform_s_undated_price():
    today = _broker("Leiloeiro Público", direct_sale=1, current_price=True, price_1=50_000, matricula="8")
    broker = _broker("Rafael Coutinho", direct_sale=1, price_1=50_000, date_1="2027-01-04 08:00", matricula="8")
    [record], _ = dedupe([today, broker], NOW)
    assert record["rounds"] == [{"n": 1, "date": "2027-01-04 08:00", "min": 50_000}]


def test_ads_of_different_court_cases_never_lend_an_undated_ad_their_case():
    a = _broker("MV Leilões", price_1=50_000, date_1="2027-02-15 11:00", matricula="8")
    b, c = (_broker("Paulo Botelho", price_1=50_000, date_1="2027-02-22 11:00", matricula="8", url=f"u{n}",
                    case_number=f"000000{n}-44.2014.5.01.0030", debt_iptu="comprador") for n in (1, 2))
    records, _ = dedupe([a, b, c], NOW)
    [shown] = [r for r in records if any(s["name"] == "MV Leilões" for s in r["sources"])]
    if len(shown["sources"]) == 3:
        assert "case_number" not in shown and "debts" not in shown


def test_a_clean_picture_goes_before_one_under_a_banner():
    banner = _broker("Rafael Coutinho", price_1=50_000, matricula="8", photos=["https://www.rafaelcoutinho.lel.br/a.jpg"])
    clean = _broker("Grupo Lance", price_1=50_000, matricula="8", photos=["https://cdn.grupolance.com.br/b.jpg"])
    [record], _ = dedupe([banner, clean], NOW)
    assert record["photos"] == ["https://cdn.grupolance.com.br/b.jpg", "https://www.rafaelcoutinho.lel.br/a.jpg"]


def test_a_price_copied_as_appraisal_does_not_hide_the_stated_one():
    lead = _broker("Leiloeiro Público", price_1=300_000, date_1="2027-01-04 08:00", matricula="8")
    stated = _broker("Rymer Leilões", price_1=300_000, appraisal=400_000, matricula="8")
    copied = _broker("Portella Leilões", price_1=300_000, appraisal=300_000, matricula="8")
    [record], _ = dedupe([lead, stated, copied], NOW)
    assert record["appraisal"] == 400_000 and "preco_divergente" in record["flags"]


def test_one_house_that_a_site_calls_a_flat():
    same = dict(city="Rio de Janeiro", case_number="0000001-11.2016.4.02.5101", area_total=100.0)
    address = "Rua das Amostras, 66"
    house = listing("Leiloeiro Público", address, kind="casa", price_1=260000.0, **same)
    flat = listing("Grupo Lance", address, kind="apartamento", price_1=520000.0, price_2=260000.0, **same)
    assert sizes(house, flat) == [2]
    other = listing("Grupo Lance", address, kind="apartamento", price_1=400000.0, **same)
    assert sizes(house, other) == [1, 1]

