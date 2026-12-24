from pathlib import Path

from screener.scrapers import mvleiloes

FIXTURES = Path(__file__).parent / "fixtures"


def test_list_and_lot():
    dated, undated = mvleiloes.parse_list((FIXTURES / "mvleiloes_list.html").read_text(encoding="utf-8"))
    assert undated["rounds"] == []
    x = mvleiloes.parse_detail((FIXTURES / "mvleiloes_lot.html").read_text(encoding="utf-8"), dated)
    assert (x.price_1, x.price_2, x.date_1) == (400000, 160000, "2099-02-15 11:00")
    assert (x.kind, x.neighbourhood, x.modality, x.matricula) == ("apartamento", "Leblon", "judicial", "06968")
    assert x.edital_url.endswith("EXEMPLO.pdf") and x.area_total == 70
