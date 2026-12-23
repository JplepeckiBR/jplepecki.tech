from pathlib import Path

from screener.scrapers import schulmann

FIXTURES = Path(__file__).parent / "fixtures"


def test_list_and_lot():
    card, = schulmann.parse_list((FIXTURES / "schulmann_list.html").read_text(encoding="utf-8"))
    x = schulmann.parse_detail((FIXTURES / "schulmann_lot.html").read_text(encoding="utf-8"), card)
    assert (x.price_1, x.price_2, x.date_1, x.date_2) == (318000, 159000, "2099-02-04 11:30", "2099-02-05 11:30")
    assert (x.kind, x.neighbourhood, x.modality) == ("casa", "Cascadura", "judicial")
    assert (x.appraisal, x.area_total, x.commission) == (318000, 163, 5)
    assert x.registry_url.endswith("/upload/rgi/1_rgi.pdf")
    assert x.description == ""
