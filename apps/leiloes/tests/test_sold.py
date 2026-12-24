import json
from pathlib import Path

from screener.scrapers import sold

FIXTURES = Path(__file__).parent / "fixtures"


class FakeClient:
    def get(self, url):
        assert url.startswith(sold.SEARCH)
        return (FIXTURES / "sold_search.json").read_text(encoding="utf-8")


def test_sold():
    [x], read, warning = sold.scrape(FakeClient())
    assert (read, warning, x.closed) == (1, "", False)
    assert x.url.startswith("https://www.sold.com.br/oferta/sala-comercial-com-28-97-m2-") and x.url.endswith("-4540470")
    assert (x.city, x.neighbourhood, x.kind, x.complement, x.cep) == ("Rio de Janeiro", "Freguesia", "comercial", "Sala 540", "22745271")
    assert (x.price_1, x.date_1, x.sale, x.direct_sale) == (119000, "2026-12-30 17:00", "venda_direta", 1)
    assert (x.area_total, x.occupancy, x.seller, x.auctioneer) == (28.97, "ocupado", "Banco Inter", "Sold Leilões")
    assert (x.matricula, x.commission, x.debt_condo, len(x.photos)) == ("419562", 5, "comprador", 2)
    assert x.registry_url.endswith(".pdf")
