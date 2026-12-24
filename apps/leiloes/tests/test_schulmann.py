from pathlib import Path

from screener.scrapers import schulmann

FIXTURES = Path(__file__).parent / "fixtures"


def test_list_and_lot():
    card, = schulmann.parse_list((FIXTURES / "schulmann_list.html").read_text(encoding="utf-8"))
    x = schulmann.parse_detail((FIXTURES / "schulmann_lot.html").read_text(encoding="utf-8"), card)
    assert (x.price_1, x.price_2, x.date_1, x.date_2) == (318000, 159000, "2099-02-04 11:30", "2099-02-05 11:30")
    assert (x.kind, x.neighbourhood, x.modality) == ("casa", "Cascadura", "judicial")
    assert (x.appraisal, x.area_total, x.commission) == (318000, 163, 5)
    assert x.registry_url.endswith("/upload/rgi/1_rgi.pdf")
    assert x.description == ""


def test_a_header_range_on_both_rounds_takes_round_1_from_the_notice():
    html = """<article class="labasoft_colspan_2">CASA EM CASCADURA</article>
    <p>1º Data Início: 28/01/2027 11:10 Término: 04/02/2027 11:30 A partir de R$ 318.000,00
    2º Data Início: 04/02/2027 11:10 Término: 04/02/2027 11:30 A partir de R$ 318.000,00</p>
    <div id="edital">Faz saber que no dia 28 (vinte e oito) de janeiro de 2027, das 11:10 horas às 11:30 horas
    será levado a leilão o imóvel da Rua das Amostras, 10.</div>"""
    card = {"url": "https://s.example/1", "title": "CASA EM CASCADURA", "address": "Rua das Amostras, 10", "label": ""}
    x = schulmann.parse_detail(html, card)
    assert (x.date_1, x.date_2) == ("2027-01-28 11:30", "2027-02-04 11:30")
