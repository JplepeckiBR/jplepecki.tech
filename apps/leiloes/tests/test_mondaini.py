from pathlib import Path

from screener.scrapers import mondaini

FIXTURES = Path(__file__).parent / "fixtures"


def page(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_mondaini():
    [card] = mondaini.parse_cards(page("mondaini_page.html"))
    x = mondaini.parse_card(card, page("mondaini_detail.html"))
    assert (x.city, x.neighbourhood, x.kind) == ("Rio de Janeiro", "Freguesia", "apartamento")
    assert (x.price_1, x.price_2, x.date_2) == (500000, 250000, "2027-01-27")
    assert (x.area_total, x.bedrooms, x.occupancy, x.modality) == (99, 3, "ocupado", "judicial")
    assert x.photos == ["https://static.wixstatic.com/media/32268d_abc~mv2.jpg"]
