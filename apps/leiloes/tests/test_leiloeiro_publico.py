from pathlib import Path

from screener.scrapers.common import keep
from screener.scrapers import leiloeiro_publico as lp

FIXTURES = Path(__file__).parent / "fixtures"


def page(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


class FakeClient:
    def get(self, url):
        return page("leiloeiro_publico_list.json" if url == lp.LIST else "leiloeiro_publico_lot.html")


def test_only_rio_lots_are_opened():
    total, lots = lp.rio_lots(page("leiloeiro_publico_list.json"))
    assert (total, [x["Lt"] for x in lots]) == (2, [3440])


def test_leiloeiro_publico():
    [x], read, warning = lp.scrape(FakeClient())
    assert (read, warning, x.closed) == (1, "", False)
    assert (x.city, x.neighbourhood, x.kind, x.complement, x.cep) == ("Cabo Frio", "Gamboa", "apartamento", "Apto 224", "28922030")
    assert x.address.startswith("RUA JORGE VEIGA, 16")
    assert (x.price_1, x.appraisal, x.date_1, x.sale, x.direct_sale) == (430000, 430000, "", "venda_direta", 1)
    assert x.current_price and keep(x)  # undated, so it stays while the site lists it
    assert (x.area_total, x.modality, x.seller, x.commission) == (56.77, "judicial", "PGFN", 5)
    assert (x.matricula, x.case_number) == ("25784", "5062691-58.2021.4.02.5101")
    assert x.edital_url.endswith("edital.pdf") and len(x.photos) == 3
    assert "Fulano" not in x.description and x.occupancy == "desconhecido"
