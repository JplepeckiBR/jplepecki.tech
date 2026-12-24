from pathlib import Path

import pytest

from screener.scrapers import leilaovip

FIXTURES = Path(__file__).parent / "fixtures"


def page(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_cards():
    cards = leilaovip.parse_cards(page("leilaovip_search.html"))
    assert [(c["category"], c["uf"], c["retired"]) for c in cards] == [
        ("Casa", "RJ", False), ("Carros", "RJ", False), ("Prédio Comercial", "RJ", True)]


def test_lot():
    card = {"url": "https://www.leilaovip.com.br/evento/anuncio/x-1", "category": "Apartamento"}
    x = leilaovip.parse_detail(page("leilaovip_lot.html"), card)
    assert (x.title, x.kind) == ("Apartamento com 79,79 m² - Centro", "apartamento")
    assert (x.city, x.neighbourhood, x.cep) == ("Nova Iguaçu", "Centro", "26255230")
    assert (x.price_1, x.appraisal) == (303311.3, 400000)
    assert x.date_1 == "2026-12-30 18:00"  # open to bids until then
    assert (x.modality, x.occupancy, x.seller, x.closed) == ("extrajudicial", "livre", "Bradesco", False)
    assert (x.area_total, x.parking, x.matricula) == (79.79, 1, "45990")
    assert x.case_number == "0100000-00.2021.5.01.0241" and not x.debt_iptu
    assert x.photos == ["https://fotos.example/a.jpg", "https://fotos.example/b.jpg"]
    assert x.edital_url.endswith("edital.pdf") and x.registry_url.endswith("matricula.pdf")
    assert "FULANO" not in x.description.upper()


class Site:
    def __init__(self, results: str):
        self.results = results

    def get(self, url, max_age_hours=None):
        return page("leilaovip_lot.html") if "/anuncio/" in url else ""

    def post(self, url, data):
        return self.results


def test_scrape_skips_vehicles():
    listings, read, _ = leilaovip.scrape(Site(page("leilaovip_search.html")))
    assert read == 2 and len(listings) == 2


def test_scrape_needs_the_results_block():
    assert leilaovip.scrape(Site("Foram encontrados <span>0 lotes</span>")) == ([], 0, "")
    with pytest.raises(RuntimeError):
        leilaovip.scrape(Site("<html></html>"))


def test_lot_with_the_price_on_its_own_row():
    html = page("leilaovip_lot.html").replace(
        '<span class="an-descitm-fll">R$ 303.311,30</span>',
        '<span class="an-descitm">Lance Inicial</span><span class="an-descitm-fll">R$ 303.311,30</span>', 1).replace(
        "Avalia&#xE7;&#xE3;o</span>", "Valor de Avalia&#xE7;&#xE3;o</span>", 1).replace(
        '<div class="an-desc">', '<p>Fotos meramente ilustrativas.</p><div class="an-desc">', 1)
    x = leilaovip.parse_detail(html, {"url": "https://www.leilaovip.com.br/evento/anuncio/x-1", "category": "Apartamento"})
    assert (x.price_1, x.appraisal, x.photos_illustrative) == (303311.3, 400000, True)
