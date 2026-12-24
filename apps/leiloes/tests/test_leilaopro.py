from pathlib import Path

from screener.scrapers import leilaopro

FIXTURES = Path(__file__).parent / "fixtures"
BASE = "https://www.rafaelcoutinho.lel.br"


def read(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_cards_and_other_states():
    found = dict(leilaopro.cards(read("leilaopro_search.html"), BASE))
    assert found[f"{BASE}/leilao/x/lote_id/1"] == "Sala em Niterói/RJ"
    assert [leilaopro.elsewhere(t) for t in found.values()] == [False, True, True]


def test_round_dates():
    html = "<div>1º LEILÃO</div><div>QUA. - 23/12/2026</div><div>08:00</div><div>2º LEILÃO SÁB. - 23/01/2027 08:00</div>"
    assert leilaopro.round_dates(html) == {1: "2026-12-23 08:00", 2: "2027-01-23 08:00"}


def test_lot():
    dates = {1: "2027-01-10 08:00", 2: "2027-01-20 08:00", 3: "2027-08-14 08:00"}
    x = leilaopro.parse_detail(read("leilaopro_lot.html"), f"{BASE}/leilao/x/lote_id/1", "Rafael Coutinho", dates, today="2026-12-23")
    assert (x.city, x.neighbourhood, x.kind, x.area_private, x.bedrooms) == ("Niterói", "Centro", "apartamento", 38, 1)
    assert (x.price_1, x.date_1, x.price_2, x.date_2) == (100000, "2027-01-10 08:00", 75000, "2027-01-20 08:00")
    assert (x.appraisal, x.commission, x.occupancy, x.modality) == (100000, 5, "ocupado", "judicial")
    assert x.case_number == "0000000-00.2020.8.19.0001"
    assert x.edital_url.endswith("/e.pdf") and x.registry_url.endswith("/m.pdf") and len(x.photos) == 1
    assert "dúvidas" not in x.description


def test_lot_in_another_state_is_dropped():
    html = read("leilaopro_lot.html").replace("NITERÓI / RJ", "SÃO PAULO / SP")
    assert leilaopro.parse_detail(html, f"{BASE}/leilao/x/lote_id/1", "Rafael Coutinho", {}) is None


def test_third_date_takes_over_when_the_priced_rounds_are_over():
    prices = {1: 250000, 2: 187500}
    dates = {1: "2026-10-27 08:00", 2: "2026-11-26 08:00", 3: "2027-06-17 08:00"}
    assert leilaopro.live_rounds(prices, dates, 187500, "2026-12-23") == [
        ("2026-10-27 08:00", 250000), ("2027-06-17 08:00", 187500)]
    assert leilaopro.live_rounds(prices, dates, 250000, "2026-10-01")[0] == ("2026-10-27 08:00", 250000)
