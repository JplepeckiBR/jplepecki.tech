from pathlib import Path

from screener.scrapers import biasi_frazao

FIXTURES = Path(__file__).parent / "fixtures"


def page(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_biasi():
    base = "https://www.biasileiloes.com.br"
    [(url, prices)] = biasi_frazao.card_prices(page("biasi_search.html"), base).items()
    x = biasi_frazao.parse_detail(page("biasi_lot.html"), url, "Biasi Leilões", prices)
    assert (x.city, x.neighbourhood, x.kind, x.occupancy) == ("Araruama", "Areal", "casa", "ocupado")
    assert (x.price_1, x.price_2) == (200000, 120000)
    assert (x.date_1, x.date_2) == ("2027-01-04 14:00", "2027-01-11 14:00")
    assert (x.area_total, x.area_land, x.bedrooms, x.matricula) == (80, 200, 2, "1234")
    assert x.edital_url.endswith("a.pdf") and x.registry_url.endswith("b.pdf") and x.photos
    assert "Fulano" not in x.description and x.modality == "extrajudicial"
