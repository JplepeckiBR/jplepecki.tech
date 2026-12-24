from pathlib import Path

from screener.scrapers import suporte_next

HTML = (Path(__file__).parent / "fixtures" / "suporte_next_list.html").read_text(encoding="utf-8")


def test_card():
    (card,) = suporte_next.cards(HTML)
    x = suporte_next.parse(card, "https://www.gustavoleiloeiro.lel.br", "Gustavo Lourenço", "G")
    assert (x.city, x.neighbourhood, x.kind, x.occupancy) == ("Rio de Janeiro", "Copacabana", "comercial", "livre")
    assert (x.price_1, x.price_2, x.date_1, x.date_2) == (116150, 58075, "2027-02-01 12:50", "2027-02-03 12:50")
    assert (x.area_total, x.complement, x.modality, x.case_number) == (
        15, "Sala 816", "judicial", "0092855-20.2005.8.19.0001")


def test_the_lot_page_adds_valuation_matricula_and_debts():
    x = suporte_next.Listing(source="Gustavo Lourenço", url="https://g.example/lote/1", title="Apartamento",
                             address="Rua das Amostras, 10")
    suporte_next.detail(x, "<p>Matrícula 47069-A Tipo Apartamento Avaliação R$ 156.000,00</p><p>IPTU R$ 1.718,00 "
                           "O arrematante paga a comissão</p><p>Observações importantes A arrematação se dará livre e desembaraçada de todos e quaisquer débitos.</p>")
    assert (x.matricula, x.appraisal, x.debt_iptu, x.debt_condo) == ("47069-A", 156000, "vendedor", "vendedor")
