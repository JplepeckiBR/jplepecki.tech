from screener import text
"""Statements of residence. The names and addresses are invented."""
import pytest

from screener import documents, text


@pytest.mark.parametrize("said", [
    "Conforme o auto de penhora, id. 7c9, a Sra. Fulana e o Sr. Beltrano residem no local.",
    "Os executados moram no imóvel.", "O filho do executado reside no referido apartamento.",
    "O imóvel serve de moradia da família.", "O imóvel é a residência do executado.",
    "O apartamento está alugado.", "Imóvel locado a terceiros.", "Imóvel ocupado pela família.",
    "Fulano não reside no endereço, eis que o imóvel da penhora encontra-se alugado para terceiros."])
def test_somebody_living_there_means_occupied(said):
    assert text.occupancy(said) == "ocupado"


@pytest.mark.parametrize("said", [
    "Caso alguém resida no local, a posse corre por conta do arrematante.",
    "Se o executado mora no imóvel, será intimado.",
    "O réu, residente e domiciliado na Rua das Amostras, 1.",
    "O executado reside no apartamento 201 da Rua das Amostras.",
    "Não reside ninguém no local.", "Nem o Sr. Fulano e nem a Sra. Beltrana residem no local.",
    "O vizinho reside no local ao lado e nada sabe.", "O caseiro mora no local.",
    "O imóvel vizinho está alugado.", "Os executados residiam no imóvel.",
    "O imóvel pode estar alugado.", "O imóvel não está alugado.",
    "Os autores moram no local. O réu não mora no local.",
    "Fulano consta no cadastro como atual ocupante da unidade, mas não tem sido visto."])
def test_traps_leave_occupancy_unknown(said):
    assert text.occupancy(said) == "desconhecido"


def test_a_statement_that_it_is_empty_contradicts_one_of_residence():
    assert text.occupancy("Os executados residem no local. Imóvel desocupado.") == "desconhecido"
    assert text.occupancy("Imóvel desocupado.", "Os executados residem no local.") == "desconhecido"


def test_the_document_reader_applies_the_same_reading():
    assert documents.occupancy(documents.fold("Os executados residem no local.")) == "ocupado"
    assert documents.occupancy(documents.fold("O executado não reside no imóvel.")) == ""
    assert documents.occupancy(documents.fold("Moram no local. O imóvel está desocupado.")) == ""


def test_let_and_to_be_vacated_is_occupied():
    said = "O imóvel está alugado, mas existe um acordo: assim que for vendido o mesmo será desocupado."
    assert text.occupancy(said) == "ocupado"
