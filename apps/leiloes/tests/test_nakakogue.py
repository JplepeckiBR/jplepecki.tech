from pathlib import Path

from screener.scrapers import nakakogue

FIXTURES = Path(__file__).parent / "fixtures"


def page(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_nakakogue():
    [auction] = nakakogue.auctions(page("nakakogue_home.html"))
    found, read = nakakogue.parse_lots(page("nakakogue_lots.html"), auction)
    assert read == 2 and len(found) == 1
    x = found[0]
    assert (x.city, x.kind, x.matricula, x.seller) == ("Belford Roxo", "apartamento", "12345", "Caixa")
    assert (x.appraisal, x.price_1, x.date_1, x.closed) == (150000, 120000, "2027-01-25 10:00", True)
    assert x.url.endswith("lotes/1#lote-002") and x.complement == ""
