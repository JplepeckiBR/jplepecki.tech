from datetime import date
from pathlib import Path

import httpx
import pytest

from screener import geo, text
from screener.http import Blocked, Client, Missing
from screener.models import Listing
from screener.scrapers import caixa, common, mega, sindicato, suporte, suporte_eventos, zuk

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
    home, office = sindicato.parse_notice(read("sindicato_notice.html"), post)
    assert (home.neighbourhood, home.kind, home.modality) == ("Barra da Tijuca", "apartamento", "judicial")
    assert (home.date_1[:10], home.date_2[:10]) == ("2027-02-22", "2027-02-24")
    assert (home.appraisal, home.price_1, home.price_2) == (700_000, 700_000, 350_000)
    assert (office.appraisal, office.kind) == (128_000, "comercial")
    assert home.area_total == 60 and home.url != office.url and home.edital_url == office.edital_url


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


def test_suporte_lot_structured_fields():
    x = suporte.parse_detail(read("suporte_lot.html"), URL, "Portella")
    assert x.sale == "leilao" and x.commission == 5 and x.auctioneer
    assert not x.closed


def test_keep_marks_past_lots():
    today = date(2026, 12, 23)
    recent, old = Listing("s", "u", "t", date_1="2026-12-01"), Listing("s", "u", "t", date_1="2026-08-01")
    assert common.keep(recent, today) and recent.closed
    assert not common.keep(old, today)
    assert common.keep(x := Listing("s", "u", "t", date_1="2027-01-01"), today) and not x.closed


def test_every_module_exposes_sources():
    names = [n for m in (suporte, mega, zuk, sindicato) for n in m.SOURCES]
    assert len(names) == len(set(names)) >= 11


@pytest.mark.parametrize("body,expected", [
    ("no dia 22.02.2027 às 12hs:20min", ["2027-02-22 12:20"]),
    ("no dia 25 /01/2027, às 12:00 horas", ["2027-01-25 12:00"]),
    ("encerrando-se o leilão no dia 09/12/ 2026, a partir das 12,00h", ["2026-12-09 12:00"]),
    ("o 1º leilão será em 5 de março de 2027", ["2027-03-05"]),
    ("débitos inscritos até 31/03/2027", []),
])
def test_sindicato_dates(body, expected):
    assert sindicato.auction_dates(body, "2026-11-01") == expected


def test_undated_old_notice_is_closed():
    post = {"url": "u", "title": "CASA EM NITERÓI", "published": "2026-10-01"}
    (x,) = sindicato.parse_notice('<div class="post-content">Casa.</div>', post, today=date(2026, 12, 23))
    assert x.closed


def test_mega_direct_sale_occupied_with_vacant_boilerplate():
    html = """<div>\nValor de Referência:\n<span>R$ 713.527,05</span></div>
    <div id="tab-description"><p>GALPAO, Padrão, OCUPADO. Área: 598,6 m² de área de terreno.</p>
    <p>Para imóveis DESOCUPADOS, as visitas serão agendadas.</p></div><p>IMÓVEL DESOCUPADO</p>"""
    x = mega.parse_detail(html, {"url": "u", "title": "Galpão - Nova Friburgo - RJ", "instances": [], "price": None,
                                 "modality": "", "status": "Imóvel à Venda"})
    assert (x.occupancy, x.price_1, x.sale, x.closed) == ("ocupado", 713_527.05, "venda_direta", False)


def test_zuk_appraisal():
    x = Listing("s", "u", "t")
    zuk.add_detail(x, "<p><b>* Valor da avaliação:</b> <span>R$1.850.000,00</span></p>")
    assert x.appraisal == 1_850_000


def test_suporte_eventos_lot():
    x = suporte_eventos.parse_detail(read("suporte_eventos_lot.html"), "https://e.com/l", "Leilão Brasil")
    assert (x.city, x.neighbourhood, x.kind, x.modality) == (
        "Rio de Janeiro", "Copacabana", "apartamento", "judicial")
    assert (x.appraisal, x.cep, x.parking, x.matricula, x.commission) == (2_200_000, "22081010", 1, "44461", 5)
    assert x.case_number == "0802044-11.2022.8.19.0251" and x.debt_condo_amount == 191_803.59
    assert x.photos and x.edital_url.endswith("edital.pdf") and x.auctioneer == "Irani Flores" and not x.seller


def test_suporte_eventos_skips_vehicles():
    html = '<script>var lote = {"bem": {"siteTitulo": "Ford Fusion placa ABC1234"}};</script>'
    assert suporte_eventos.parse_detail(html, "u", "s") is None


@pytest.mark.parametrize("body,expected", [
    ("quem mais der a partir do valor de avaliação ou, no dia 2, desde que não seja preço vil (ou seja, 50% do valor)",
     (100_000, 50_000)),
    ("a quem mais der a partir de 80% do valor de avaliação, ou no dia 26/02, desde que não represente preço vil "
     "(ou seja, 60% do valor da avaliação)", (80_000, 60_000)),
    ("no dia 17/12, a partir de 75% do valor da avaliação do imóvel", (None, 75_000)),
    ("a quem mais der acima da avaliação, ou no dia 2, a partir de 60% do valor da avaliação", (100_000, 60_000)),
])
def test_sindicato_minimums(body, expected):
    assert sindicato.minimums(body, 100_000)[:2] == expected


def test_zuk_failed_auction_still_takes_proposals():
    x = Listing("s", "u", "t", price_1=50_000)
    zuk.add_detail(x, "<p>Encerra em 21/12/26 às 13h05</p><p>Este leilão já foi encerrado, mas ainda aceita propostas</p>")
    assert (x.sale, x.date_1) == ("venda_direta", "") and common.keep(x) and not x.closed
