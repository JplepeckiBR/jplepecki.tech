import pytest

from screener import geo


@pytest.mark.parametrize("address,title,expected", [
    ("Estrada da Gávea, nº 681, São Conrado/RJ", "", "São Conrado"),
    ("Rua Barão de Ipanema, 10, Copacabana", "", "Copacabana"),
    ("Estrada do Galeão, 100", "Sala no Jardim Guanabara", "Jardim Guanabara"),
    ("Estrada da Gávea, 681, Gávea", "", "Gávea"),
    ("EST. DA GÁVEA, 681, BL. 1, SÃO CONRADO, RIO DE JANEIRO/RJ", "", "São Conrado")])
def test_a_street_s_name_does_not_outweigh_a_stated_neighbourhood(address, title, expected):
    assert geo.locate(address, title) == (geo.RIO, expected)
