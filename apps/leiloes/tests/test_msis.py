from pathlib import Path

from screener.scrapers import msis

FIXTURES = Path(__file__).parent / "fixtures"
BASE = "https://www.silasleiloeiro.lel.br"


def test_list_and_lot():
    card, = msis.parse_list((FIXTURES / "msis_list.html").read_text(encoding="utf-8"))
    assert card["id"] == "100" and card["dates"] == ["2099-01-22", "2099-01-26"]
    x, = msis.parse_detail((FIXTURES / "msis_lot.html").read_text(encoding="utf-8"), card, "Teste", BASE, "Teste")
    assert (x.price_1, x.price_2, x.date_1, x.date_2) == (360000, 180000, "2099-01-22 12:00", "2099-01-26 12:00")
    assert (x.city, x.occupancy, x.modality) == ("Niterói", "ocupado", "judicial")
    assert x.edital_url == f"{BASE}/Edital.asp?na=22191"
    assert x.registry_url == f"{BASE}/Arquivos/000001/rgi%201.pdf"
    assert x.photos == [f"{BASE}/Arquivos/000001/foto.png"]
