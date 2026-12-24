from pathlib import Path

from screener.scrapers import lance_fidalgo

FIXTURES = Path(__file__).parent / "fixtures"


def page(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_lance_no_leilao():
    url = "https://www.lancenoleilao.com.br/loteVendaDireta.php?idLote=1"
    x = lance_fidalgo.parse_detail(page("lance_lot.html"), url, "Lance no Leilão")
    assert (x.city, x.neighbourhood, x.kind, x.sale) == ("Rio de Janeiro", "Campo Grande", "apartamento",
                                                         "venda_direta")
    assert (x.price_1, x.matricula, x.occupancy, x.modality) == (117280, "1234", "ocupado", "extrajudicial")
    assert x.photos[0].startswith("https://www.lancenoleilao.com.br/sishp/")
