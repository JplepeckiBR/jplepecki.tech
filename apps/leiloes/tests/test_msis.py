from pathlib import Path

from bs4 import BeautifulSoup

from screener.http import Blocked
from screener.scrapers import msis

FIXTURES = Path(__file__).parent / "fixtures"
BASE = "https://www.silasleiloeiro.lel.br"


def test_list_and_lot():
    card, = msis.parse_list((FIXTURES / "msis_list.html").read_text(encoding="utf-8"))
    assert card["id"] == "100" and card["dates"] == ["2099-01-22", "2099-01-26"]
    x, = msis.parse_detail((FIXTURES / "msis_lot.html").read_text(encoding="utf-8"), card, "Teste", BASE, "Teste")
    assert (x.price_1, x.price_2, x.date_1, x.date_2) == (360000, 180000, "2099-01-22 12:00", "2099-01-26 12:00")
    assert (x.city, x.occupancy, x.modality) == ("Niterói", "ocupado", "judicial")
    assert x.edital_url == f"{BASE}/Edital.asp?na=22191"
    assert x.registry_url == f"{BASE}/Arquivos/000001/rgi%201.pdf"
    assert x.photos == [f"{BASE}/Arquivos/000001/foto.png"]


def test_the_window_with_the_other_pictures_of_the_lot():
    asked = []

    def fetch(url):
        asked.append(url)
        n = int(url.rpartition("=")[2])
        return f"setaFoto('Arquivos\\000001\\{n}.jpg',{n - 1},{n + 1})" if n < 9 else "fim"

    def block(count):
        return BeautifulSoup(f"""<div>{count} imagens <a onclick="abrirModalFoto('7')">ver</a></div>""", "html.parser")

    assert msis.gallery(fetch, BASE, block(2), "2 imagens") == [f"{BASE}/Arquivos/000001/7.jpg", f"{BASE}/Arquivos/000001/8.jpg"]
    assert len(msis.gallery(fetch, BASE, block(15), "15 imagens")) == 2 and len(asked) == 5
    assert msis.gallery(fetch, BASE, block(1), "") == []

    def refused(url):
        raise Blocked("403")

    assert msis.gallery(refused, BASE, block(2), "2 imagens") == []


def test_the_matricula_after_a_plot_called_lote():
    html = """<div id="divLote1">Lote nº 1 cód do lote 1/2 TERRENO - LOTE 1, da AVENIDA BRASIL, CAMPO GRANDE. MATRÍCULA n. 12.345 do 12º OFÍCIO
    Fechamento: 18/02/2099 às 20:00 Lance inicial R$ 400.000,00 Observação: nada</div>"""
    card = {"id": "1", "title": "TERRENO - CAMPO GRANDE - RJ", "address": "", "type": "", "dates": ["2099-02-18"]}
    x, = msis.parse_detail(html, card, "Teste", BASE, "Teste")
    assert x.matricula == "12345"
