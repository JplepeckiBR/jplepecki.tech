from pathlib import Path

from screener.scrapers import paulobotelho

FIXTURES = Path(__file__).parent / "fixtures"


def test_list_and_lot():
    card, = paulobotelho.parse_list((FIXTURES / "paulobotelho_list.html").read_text(encoding="utf-8"))
    assert card["dates"] == ["2099-02-22 11:00", "2099-02-23 11:00"]
    x = paulobotelho.parse_detail((FIXTURES / "paulobotelho_lot.html").read_text(encoding="utf-8"), card)
    assert (x.appraisal, x.price_1, x.price_2) == (480000, 480000, 240000)
    assert (x.kind, x.neighbourhood, x.bedrooms, x.area_total) == ("apartamento", "Tijuca", 2, 72)
    assert (x.matricula, x.commission, x.modality) == ("12345", 5, "judicial")
    assert x.edital_url == paulobotelho.BASE + "/editais/bens-imoveis-2099/1"
    assert x.photos == [paulobotelho.BASE + "/frontend/images/770x350/1_FOTO1.JPG"]
