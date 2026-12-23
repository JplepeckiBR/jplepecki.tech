from datetime import date
from pathlib import Path

import httpx
import pytest

from screener import filters, geo, report, text
from screener.http import Blocked, Client, Missing
from screener.models import Listing
from screener.scrapers import caixa, mega, sindicato, suporte, zuk

FIXTURES = Path(__file__).parent / "fixtures"
URL = "https://www.portellaleiloes.com.br/oferta/leilao/imoveis/apartamentos/3831/id-3831/x"


def read(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def test_suporte_search_links():
    links = suporte.lot_links(read("suporte_search.html"), "https://www.portellaleiloes.com.br")
    assert len(links) == 15
    assert any("apartamento-na-barra-da-tijuca" in u for u in links)


def test_suporte_lot():
    x = suporte.parse_detail(read("suporte_lot.html"), URL, "Portella")
    assert (x.neighbourhood, x.kind, x.occupancy, x.modality) == (
        "Barra da Tijuca", "apartamento", "desconhecido", "judicial")
    assert (x.appraisal, x.price_1, x.price_2) == (700_000, 700_000, 350_000)
    assert (x.date_1, x.date_2) == ("2027-02-22 12:20", "2027-02-24 12:20")
    assert x.edital_url.endswith(".pdf") and x.registry_url.endswith(".pdf")


@pytest.mark.parametrize("raw,expected", [
    ("Imóvel desocupado", "livre"),
    ("Apartamento - ocupado", "ocupado"),
    ("O imóvel encontra-se ocupado", "ocupado"),
    ("ocupado pelo executado", "ocupado"),
    ("Caso o imóvel esteja ocupado, caberá ao arrematante a desocupação", "desconhecido"),
    ("Apartamento com 3 quartos", "desconhecido"),
])
def test_occupancy(raw, expected):
    assert text.occupancy(raw) == expected


@pytest.mark.parametrize("texts,expected", [
    (("Av. Lúcio Costa, 3150",), "Barra da Tijuca"),
    (("Rua Barão de Ipanema, 10, Copacabana", "próximo a Ipanema"), ""),
    (("Rua Visconde de Pirajá, 1, Ipanema",), "Ipanema"),
    (("Rua X, 1", "Apartamento no Leblon"), "Leblon"),
    (("Rua Conde de Bonfim, Tijuca",), ""),
])
def test_neighbourhood(texts, expected):
    assert text.neighbourhood(*texts) == expected


def test_kind_uses_first_word():
    assert text.kind("Apartamento com vaga na garagem") == "apartamento"
    assert text.kind("Terreno com casa") == "terreno"


def test_filters():
    today = date(2026, 12, 22)
    c = filters.Criteria()
    x = Listing("s", "u", "t", city="Rio de Janeiro", neighbourhood="Leblon", kind="casa", appraisal=6_000_000,
                price_2=3_000_000, date_1="2027-01-10 12:00")
    assert filters.is_candidate(x, c, today) and filters.in_price_range(x, c)
    x.occupancy = "ocupado"
    assert not filters.is_candidate(x, c, today)
    x.occupancy, x.date_1 = "desconhecido", "2026-12-01 12:00"
    assert not filters.is_candidate(x, c, today)


def test_mega_search_and_lot():
    cards = mega.parse_cards(read("mega_search.html"))
    assert len(cards) == 36
    card = next(c for c in cards if "Leblon" in c["title"])
    x = mega.parse_detail(read("mega_lot.html"), card)
    assert (x.neighbourhood, x.kind, x.modality) == ("Leblon", "apartamento", "judicial")
    assert (x.appraisal, x.price_1, x.price_2) == (13_213_333, 13_213_333, 7_927_999.80)
    assert (x.date_1, x.date_2) == ("2027-01-22 15:00", "2027-02-15 15:00")
    assert x.address.startswith("Avenida Delfim Moreira, 54")
    assert "edital" in x.edital_url and "matricula" in x.registry_url


def test_zuk_search_and_lot():
    cards, total = zuk.parse_search(read("zuk_search.html"))
    assert (len(cards), total) == (8, 8)
    x = next(c for c in cards if c.neighbourhood == "Leblon")
    assert x.url.startswith("https://www.kwara.com.br/")  # partner lot
    assert (x.kind, x.price_1, x.date_2) == ("apartamento", 11_840_317.53, "2027-02-18 14:30")
    zuk.add_detail(x, read("zuk_lot.html"))
    assert x.occupancy == "ocupado"


def test_sindicato_search_and_notice():
    posts = sindicato.parse_search(read("sindicato_search.html"))
    assert len(posts) == 10 and posts[0]["published"] == "2026-12-01"
    post = {"url": "u", "title": "SALA E APARTAMENTO NA BARRA DA TIJUCA", "published": "2026-12-01"}
    x = sindicato.parse_notice(read("sindicato_notice.html"), post)
    assert (x.neighbourhood, x.kind, x.modality) == ("Barra da Tijuca", "apartamento", "judicial")
    assert (x.date_1[:10], x.date_2[:10]) == ("2027-02-22", "2027-02-24")


def test_dead_link_skips_only_that_lot():
    base = suporte.SITES["Rodrigo Costa"]
    good = f"{base}/oferta/leilao/imoveis/apartamentos/1/id-1/ok"
    dead = f"{base}/oferta/leilao/imoveis/apartamentos/2/id-2/apartamento-em-guarapari"

    class Fake:
        def get(self, url):
            if url == dead:
                raise Missing(url)
            if url == good:
                return read("suporte_lot.html")
            return f'<a href="{good}"></a><a href="{dead}"></a>'

    listings, total, warning = suporte.scrape(Fake(), "Rodrigo Costa")
    assert (len(listings), total, warning) == (1, 1, "")


def test_caixa_csv():
    rows = caixa.parse((FIXTURES / "caixa.csv").read_text(encoding="latin-1"))
    x = rows[0]
    assert (x.city, x.kind, x.price_1, x.appraisal) == ("Araruama", "casa", 58_350.13, 132_000)
    assert x.url.startswith("https://venda-imoveis.caixa.gov.br/") and x.direct_sale == 1


@pytest.mark.parametrize("address,expected", [
    ("Rua Barão de Ipanema, 10, Copacabana", ("Rio de Janeiro", "Copacabana")),
    ("Rua X, 5, Icaraí, Niterói/RJ", ("Niterói", "")),
    ("Av. das Américas, 100, Barra da Tijuca, Rio de Janeiro/RJ", ("Rio de Janeiro", "Barra da Tijuca")),
    ("Rua Conde de Bonfim, 1, Tijuca", ("Rio de Janeiro", "Tijuca")),
    ("Rua Teresópolis, 3, Méier", ("Rio de Janeiro", "Méier")),
])
def test_locate(address, expected):
    assert geo.locate(address) == expected


def test_outside_state():
    assert geo.outside_state("Alameda San Rafael, 95, Guarapari/ES")
    assert not geo.outside_state("Rua X, 1, Niterói/RJ")


def test_caixa_reads_a_downloaded_file(tmp_path):
    listings, total, note = caixa.scrape(path=FIXTURES / "caixa.csv")
    assert total == len(listings) > 30 and "21/12/2026" in note
    with pytest.raises(Blocked):
        caixa.scrape(path=tmp_path / "missing.csv")


def test_captcha_page_counts_as_blocked(tmp_path):
    client = Client(cache_dir=tmp_path, delay=0)
    client.http = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(
        404 if r.url.path == "/robots.txt" else 200, text="<head><title>Radware Bot Manager CAPTCHA</title>")))
    with pytest.raises(Blocked):
        client.get("https://example.com/x")
    assert not list(tmp_path.iterdir())


def test_city_with_apostrophe():
    assert geo.locate("Rua Topázio, 19", "Apartamento em São Pedro D`Aldeia")[0] == "São Pedro da Aldeia"


def test_short_address_with_odd_neighbourhood_names():
    x = Listing("s", "u", "t", address="Rua A, 1, Vila (Nova", neighbourhood="Vila (Nova")
    assert report.short_address(x) == "Rua A, 1"
