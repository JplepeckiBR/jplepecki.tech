import pytest

from screener import documents, fields
from screener.dedupe import dedupe

from test_dedupe import NOW, _broker


# The platform's figure as republished is its floor, not proof of today's price.
def test_the_platforms_floor_does_not_undercut_a_round_still_to_come():
    today = _broker("Leiloeiro Público", direct_sale=1, sale="venda_direta", current_price=True, price_1=337_500,
                    matricula="8")
    later = _broker("Grupo Lance", price_1=450_000, date_1="2027-03-16 10:00", matricula="8")
    [record], _ = dedupe([today, later], NOW)
    assert (record["price"], record["rounds"], record["sale"]) == (
        450_000, [{"n": 1, "date": "2027-03-16 10:00", "min": 450_000}], "venda_direta")
    assert "preco_divergente" in record["flags"] and len(record["sources"]) == 2


@pytest.mark.parametrize("said", [
    "3 - Débitos de IPTU e Condomínio ficarão por conta do VENDEDOR até a data de encerramento do leilão, após a data "
    "de encerramento do leilão as despesas serão por conta do COMPRADOR.",
    "IPTU Anual: R$ 531,61 Ficarão a cargo do arrematante as custas de desocupação. OS DÉBITOS DE IPTU E CONDOMÍNIO "
    "SERÃO QUITADOS PELO VENDEDOR ATÉ A DATA DO LEILÃO."])
def test_what_is_owed_up_to_the_auction_is_the_seller_s(said):
    found = fields.debts(said)
    assert (found.get("debt_iptu"), found.get("debt_condo")) == ("vendedor", "vendedor")


@pytest.mark.parametrize("said", [
    "Os débitos de condomínio não ficarão sub-rogados no preço.",
    "Salvo os débitos de condomínio, todos os débitos serão sub-rogados no preço."])
def test_a_denial_or_an_opening_exception_clears_no_condominium_debt(said):
    assert fields.debts(said).get("debt_condo") != "vendedor"
    assert documents.debts(documents.fold(said)).get("debt_condo") != "vendedor"
