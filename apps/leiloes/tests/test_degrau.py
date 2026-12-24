from pathlib import Path

from screener.scrapers import degrau

FIXTURES = Path(__file__).parent / "fixtures"


def read(name):
    return (FIXTURES / name).read_text(encoding="utf-8")


def state(**changes):
    live = {k: None for k in degrau._KEEP}
    live |= {"StatusLote": "Aberto", "QtdPracas": 2, "PracaAtual": 1, "ValorAvaliacao": 184000.0, "Comissao": 5.0,
             "DataHoraAberturaPrimeiraPraca": "2027-01-19T10:00:00",
             "DataHoraEncerramentoPrimeiraPraca": "1900-01-01T00:00:00",
             "DataHoraAberturaSegundaPraca": "2027-01-25T10:00:00",
             "ValorMinimoLancePrimeiraPraca": 208316.16, "ValorMinimoLanceSegundaPraca": 130000.0}
    return live | changes


def test_sitemap_keeps_only_the_state():
    total, lots = degrau.parse_sitemap(read("degrau_sitemap.xml"))
    assert total == 2 and [e["id"] for e in lots] == [10875]
    assert lots[0]["cep"] == "26123410" and lots[0]["url"].endswith("/10875/")


def test_bidders_are_dropped_from_the_reply():
    live = {"StatusLote": "Aberto", "UsuarioLanceAtual": "apelido", "Vencedor": {"Apelido": "apelido"}}
    reply = {"Lotes": [{"ID_Leiloes_Lote": 7, "GetLoteRealTime": [live], "LancesPropostas": {}}]}
    assert "apelido" not in str(degrau.public_state(reply))


def test_lot():
    entry = degrau.parse_sitemap(read("degrau_sitemap.xml"))[1][0]
    x = degrau.parse_detail(read("degrau_lot.html"), entry, state(), "Franco Leilões")
    assert (x.city, x.neighbourhood, x.kind) == ("Belford Roxo", "Xavantes", "apartamento")
    assert (x.area_private, x.bedrooms, x.parking) == (52, 2, 1)
    assert (x.date_1, x.price_1, x.date_2, x.price_2) == ("2027-01-19 10:00", 208316.16, "2027-01-25 10:00", 130000.0)
    assert (x.appraisal, x.commission, x.occupancy, x.modality) == (184000.0, 5.0, "ocupado", "extrajudicial")
    assert x.edital_url.endswith("e.pdf") and x.registry_url.endswith("m.pdf") and len(x.photos) == 1
    assert x.seller == "Caixa" and x.complement == "Apto 401, Bloco 02" and x.matricula == "31386"
    assert x.financing is None and x.fgts is None and x.debt_condo == "comprador" and not x.closed


def test_suspended_lot_is_closed():
    entry = degrau.parse_sitemap(read("degrau_sitemap.xml"))[1][0]
    x = degrau.parse_detail(read("degrau_lot.html"), entry, state(StatusLote="Suspenso"), "Franco Leilões")
    assert x.closed


def test_neighbours_are_not_published():
    html = read("degrau_lot.html").replace("Matrícula: 31386 Ofício: 12.",
                                          "Terreno confrontando nos fundos com o lote de Fulano ou sucessores.")
    entry = degrau.parse_sitemap(read("degrau_sitemap.xml"))[1][0]
    assert "Fulano" not in degrau.parse_detail(html, entry, state(), "Franco Leilões").description


def test_a_building_described_by_its_plot_is_not_land():
    entry = degrau.parse_sitemap(read("degrau_sitemap.xml"))[1][0]
    html = read("degrau_lot.html").replace("Apartamento com 52m²", "Terreno de 359m² | Constr. de 2.490m²", 1)
    x = degrau.parse_detail(html, entry, state(), "Franco Leilões")
    assert (x.kind, x.area_total) == ("comercial", 2490)


def test_a_valuation_that_differs_from_the_page_text_is_flagged():
    entry = degrau.parse_sitemap(read("degrau_sitemap.xml"))[1][0]
    html = read("degrau_lot.html") + "<p>Avaliação: R$182.000,00</p>"
    assert "preco_divergente" in degrau.parse_detail(html, entry, state(), "Destak Leilões").flags
    assert "preco_divergente" not in degrau.parse_detail(read("degrau_lot.html"), entry, state(), "Destak Leilões").flags
