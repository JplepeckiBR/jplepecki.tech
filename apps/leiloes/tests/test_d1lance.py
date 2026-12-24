from pathlib import Path

import pytest

from screener.scrapers import d1lance

FIXTURES = Path(__file__).parent / "fixtures"
URL = "https://d1lance.com.br/lote/charitas-niteroirj/2642"


def page(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_lot():
    x = d1lance.parse_detail(page("d1lance_lot.html"), URL)
    assert (x.title, x.kind) == ("Apartamento - 2 vagas - Charitas - Niterói - RJ", "apartamento")
    assert (x.address, x.neighbourhood, x.city) == ("Rua Clotilde Maria Linhares Pinsky, 1", "Charitas", "Niterói")
    assert (x.complement, x.cep, x.parking) == ("Apto 804, Bloco B", "24370040", 2)
    assert (x.price_1, x.price_2, x.appraisal) == (1555693.79, 933416.27, 1490000)
    assert (x.date_1, x.date_2) == ("2027-02-18 15:00", "2027-03-10 15:00")
    assert (x.modality, x.sale, x.occupancy, x.commission) == ("judicial", "leilao", "ocupado", 5)
    assert x.area_total is None  # the only figure is the whole plot's
    assert (x.matricula, x.case_number, x.seller) == ("19665", "0005923-04.2022.8.26.0562", "")
    assert (x.debt_iptu_amount, x.debt_condo) == (24223.08, "vendedor")
    assert x.edital_url == "https://d1lance.com.br/edital_do_leilao/2642"
    assert x.registry_url == "https://midia.d1lance.com.br/public/documentos/lotes/anexos/matr%C3%ADcula.pdf"
    assert len(x.photos) == 2 and "FULANO" not in str(x).upper()


class Site:
    def __init__(self, home: str):
        self.home, self.read = home, []

    def get(self, url):
        self.read.append(url)
        return self.home if url == d1lance.LIST else page("d1lance_lot.html")


def test_scrape_opens_only_rj_lots():
    site = Site(page("d1lance_list.html"))
    listings, read, _ = d1lance.scrape(site)
    assert read == 1 and len(listings) == 1 and site.read == [d1lance.LIST, URL]


def test_scrape_needs_lots():
    with pytest.raises(RuntimeError):
        d1lance.scrape(Site("<html></html>"))


@pytest.mark.parametrize("phrase,who", [("os débitos do imóvel são do comprador, assim como ITBI", "comprador"),
                                        ("o imóvel é vendido livre de débitos. ITBI", "vendedor")])
def test_the_page_s_summary_says_who_pays_the_debts(phrase, who):
    html = page("d1lance_lot.html").replace("Débitos informados", "Outros")
    x = d1lance.parse_detail(html + f"<p>Dívidas: {phrase}</p>", URL)
    assert (x.debt_iptu, x.debt_condo) == (who, who)
