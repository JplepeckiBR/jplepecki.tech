"""Wordings of a valuation that were missed, taken from real pages and anonymised."""
from pathlib import Path

import pytest

from screener import documents as d
from screener.models import Listing
from screener.scrapers import leilaopro, mvleiloes, sindicato

FIXTURES = Path(__file__).parent / "fixtures"


def test_instalment_floor_is_not_a_second_appraisal():
    text = d.fold("(RE)AVALIAÇÃO: R$ 59.500,00. O valor mínimo da avaliação do bem para que o parcelamento "
                  "seja autorizado, deverá ser de R$ 20.000,00.")
    assert d.appraisal(text) == 59500


def test_value_the_appraiser_attributes():
    assert d.appraisal(d.fold("ATRIBUO ao bem acima descrito o valor de R$ 183.158,42.")) == 183158.42
    assert d.appraisal(d.fold("Valor atribuído à causa: R$ 90.000,00.")) is None


def test_total_of_two_lots_is_not_one_lot_appraisal():
    text = d.fold("(RE)AVALIAÇÃO: R$ 650.000,00. (RE)AVALIAÇÃO TOTAL: R$ 1.370.000,00.")
    assert d.appraisal(text) == 650000
    assert d.appraisal(d.fold("AVALIAÇÃO TOTAL: R$ 150.000,00")) == 150000


@pytest.mark.parametrize("unit, value, number", [("401", 720000, "65954"), ("402", 650000, "65955")])
def test_numbered_lots(unit, value, number):
    lot = ("0{n}) Apartamento {u} do edifício à Rua Exemplo, nº 363, matriculado sob o nº {m}. "
           "(RE)AVALIAÇÃO: R$ {v},00. ")
    text = (lot.format(n=1, u="401", m="65.954", v="720.000") + lot.format(n=2, u="402", m="65.955", v="650.000")
            + "(RE)AVALIAÇÃO TOTAL: R$ 1.370.000,00. Débitos do apartamento 401 e do apartamento 402.")
    got = d.from_edital(text, Listing(source="", url="", title="", address="Rua Exemplo, nº 363",
                                      complement=f"Apto {unit}"))
    assert (got["appraisal"], got["matricula"]) == (value, number)


@pytest.mark.parametrize("sentence", ["Avaliação: R$ 2.550.000,00 (dois milhões).",
                                      "ATRIBUO ao bem acima descrito o valor de R$ 2.550.000,00."])
def test_mvleiloes_wording(sentence):
    html = (FIXTURES / "mvleiloes_lot.html").read_text(encoding="utf-8")
    card = mvleiloes.parse_list((FIXTURES / "mvleiloes_list.html").read_text(encoding="utf-8"))[0]
    html = html.replace("avaliado em R$ 400.000,00.", ".")
    x = mvleiloes.parse_detail(html.replace("<p>Condições", f"<p>{sentence}</p><p>Condições"), card)
    assert x.appraisal == 2550000


def test_sindicato_attributed_value():
    body = "FOI ATRIBUÍDO AO IMÓVEL O VALOR DE R$ 353.000,00 (trezentos e cinquenta e três mil reais)."
    assert [p[2] for p in sindicato.split_properties(body)] == [353000]


def test_leilaopro_value_on_the_next_line():
    html = (FIXTURES / "leilaopro_lot.html").read_text(encoding="utf-8")
    html = html.replace('id="collapseDescricao">', 'id="collapseDescricao"><p>Avaliação:</p><p>R$ 11.000.000,00</p>')
    x = leilaopro.parse_detail(html, "https://www.rafaelcoutinho.lel.br/leilao/x/lote_id/1", "Rafael Coutinho", {},
                               today="2026-12-23")
    assert x.appraisal == 11_000_000


def test_stated_second_minimum_beats_the_legal_floor():
    text = d.fold("Preço vil: inferior a 50% do valor da avaliação. AVALIAÇÃO: R$ 600.000,00. "
                  "LANCE MÍNIMO NO 2º LEILÃO: R$ 450.000,00.")
    assert d.rounds(text, 600000)["price_2"] == 450000


def test_select_keeps_every_block_of_the_unit_in_a_two_unit_notice():
    listing = Listing(source="x", url="https://x.example/1", title="Apartamento", address="Rua das Amostras, 100, Apto 406",
                      complement="Apto 406", kind="apartamento")
    notice = (
        "LOTE 1 - APTO 404 da Rua das Amostras, 100, com área de 57,00 m². "
        "LOTE 2 - APTO 406 da Rua das Amostras, 100, com área de 58,80 m². "
        "AUTO DE AVALIAÇÃO 1: imóvel residencial situado em prédio de quatro pavimentos, em bom estado de "
        "conservação, servido de transporte e comércio, com portaria e área comum, que corresponde ao apto 406 da "
        "Rua das Amostras, 100. Registrado no 4º Ofício de Registro de Imóveis. "
    )
    passage, several = d.select(notice, listing)
    assert several
    assert "58,80" in passage and "4º Ofício" in passage
    assert "57,00" not in passage
