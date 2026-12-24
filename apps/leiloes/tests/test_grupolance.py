from pathlib import Path

from screener.scrapers import grupolance

FIXTURES = Path(__file__).parent / "fixtures"


def page(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_grupolance():
    [card] = grupolance.parse_cards(page("grupolance_state.html"))
    x = grupolance.parse_detail(page("grupolance_lot.html"), card)
    assert (x.city, x.neighbourhood, x.kind, x.bedrooms, x.area_total) == ("Rio de Janeiro", "Tijuca",
                                                                           "apartamento", 4, 100)
    assert (x.price_1, x.price_2, x.date_1) == (520000, 260000, "2027-01-02 08:00")
    assert (x.matricula, x.commission, x.occupancy, x.modality) == ("12345", 5, "livre", "judicial")
    assert x.case_number and x.edital_url.startswith("https://")
