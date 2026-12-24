"""Synthetic snippets only: no real person, case or property appears here."""
import json

import pytest

from screener import documents as d
from screener.models import Listing

SINGLE = """EDITAL DE LEILÃO. Processo nº 0000001-02.2026.8.19.0001. No dia 03/02/2027, às 12h, acima do valor da
avaliação, ou no dia 05/02/2027, às 12h, pela melhor oferta. IMÓVEL: Rua das Amostras, nº 10, apartamento 201,
matrícula nº 12.345 do 5º Ofício de Registro de Imóveis, com área edificada de 82m², 3 quartos, sendo uma suíte,
1 quarto de empregada, com direito a 2 (duas) vagas de garagem. Avaliação: R$ 500.000,00. Débitos de IPTU:
R$ 3.210,50. Condomínio: R$ 9.000,00. O imóvel será vendido livre de dívidas, com a sub-rogação dos débitos de
IPTU no preço, na forma do art. 130 do CTN. Caberá ao arrematante pagar as cotas condominiais em atraso.
Comissão do leiloeiro de 5% sobre a arrematação. Em caso de acordo, comissão de 2,5%."""

TWO_LOTS = """EDITAL DE LEILÃO. LOTE 1: Rua das Amostras, nº 10, apartamento 201, matrícula nº 11.111 do 5º RGI,
com área edificada de 50m². Avaliação: R$ 300.000,00. LOTE 2: Rua dos Testes, nº 99, apartamento 7,
matrícula nº 22.222 do 9º RGI, com área edificada de 140m². Avaliação: R$ 900.000,00.
Condições gerais: comissão do leiloeiro de 5% sobre o valor da arrematação."""


def listing(**kw):
    return Listing(**{"source": "x", "url": "https://example.com/1", "title": "", "kind": "apartamento",
                      "address": "Rua das Amostras, nº 10 - Apto 201", **kw})


def test_single_property_notice():
    f = d.from_edital(SINGLE, listing())
    assert f["matricula"] == "12345"
    assert f["cartorio"] == "5º Ofício de Registro de Imóveis"
    assert f["case_number"] == "0000001-02.2026.8.19.0001"
    assert (f["area_private"], f["bedrooms"], f["suites"], f["parking"]) == (82, 3, 1, 2)
    assert (f["appraisal"], f["price_1"]) == (500000, 500000)
    assert (f["date_1"], f["date_2"]) == ("2027-02-03 12:00", "2027-02-05 12:00")
    assert "price_2" not in f  # "melhor oferta" states no minimum
    assert (f["debt_iptu"], f["debt_condo"]) == ("vendedor", "comprador")
    assert (f["debt_iptu_amount"], f["debt_condo_amount"]) == (3210.5, 9000)
    assert f["commission"] == 5


def test_many_lots_only_the_matching_one():
    f = d.from_edital(TWO_LOTS, listing())
    assert (f["matricula"], f["area_private"], f["appraisal"], f["commission"]) == ("11111", 50, 300000, 5)


def test_many_lots_without_a_match_leaves_property_fields_empty():
    f = d.from_edital(TWO_LOTS, listing(address="Apartamento na Barra"))
    assert not {"matricula", "area_private", "appraisal", "cartorio"} & f.keys()


def test_notice_about_another_street_is_ignored():
    assert d.from_edital(SINGLE, listing(address="Rua Inexistente, nº 5")) == {}


@pytest.mark.parametrize("sentence, expected", [
    ("O imóvel encontra-se ocupado.", "ocupado"),
    ("O apartamento está desocupado.", "livre"),
    ("Imóvel ocupado pelo antigo proprietário.", "ocupado"),
    ("Caso o imóvel esteja ocupado, a desocupação correrá por conta do arrematante.", ""),
    ("A desocupação do imóvel ocupado é responsabilidade do arrematante.", ""),
    ("Intimem-se os ocupantes.", ""),
    ("O imóvel não está ocupado segundo o autor.", ""),
    ("O imóvel está desocupado. Situação: ocupado.", ""),
])
def test_occupancy_needs_a_statement(sentence, expected):
    assert d.occupancy(d.fold(sentence)) == expected


def test_conflicting_commission_is_left_out():
    assert d.commission(d.fold("Comissão de 5% ao leiloeiro. O arrematante pagará 3% de comissão.")) is None


def test_staff_and_tax_numbers_are_not_the_matricula():
    text = d.fold("Oficial Substituto, matrícula nº 94/1234. Imposto predial sob a matrícula nº 3.106.375-3. "
                  "Leiloeiro matriculado na JUCERJA sob o nº 123.")
    assert d.matriculas_in(text) == []


def test_national_registry_code_is_checked():
    digits = "08858320012345"
    check = 98 - int(digits) * 100 % 97
    good = f"CNM:088583.2.0012345-{check:02d}\nMATRÍCULA"
    assert d.registry_number(good) == "12345"
    assert d.registry_number(good.replace("0012345", "0012845")) == ""  # a misread digit fails the check


def test_needs_ocr():
    assert d.needs_ocr("Valide aqui este documento")
    assert not d.needs_ocr("O imóvel de que trata o presente edital do leilão na forma da lei. " * 8)


def test_a_scan_under_a_stamp_is_read_too():
    stamp = "O presente documento é a cópia da matrícula que foi solicitada por meio do portal, na forma da lei. " * 4
    typed = stamp * 8
    assert d.ocr_plan([stamp, typed]) == []
    assert d.ocr_plan([stamp, typed], {1, 2}) == [1]


def test_which_pages_are_scans(monkeypatch):
    listed = """page   num  type   width height color comp bpc  enc interp  object ID x-ppi y-ppi size ratio
--------------------------------------------------------------------------------------------
   1     0 image    1653  2338  gray    1   8  jpeg   no        12  0   200   200  210K 5.6%
   2     1 image     120   120  rgb     3   8  image  no        15  0   200   200 1.2K 2.8%
   3     2 smask    1653  2338  gray    1   8  jpeg   no        12  0   200   200  210K 5.6%
   4     3 image     652   793  rgb     3   8  image  no   [inline]      96    96    0B 0.0%
   5     4 image    1653   800  gray    1   8  jpeg   no        13  0   200   200  210K 5.6%
   5     5 image    1653   800  gray    1   8  jpeg   no        14  0   200   200  210K 5.6%
"""
    monkeypatch.setattr(d, "_run", lambda *a: listed)
    assert d.scans("x.pdf") == {1, 4, 5}


def test_apply_fills_only_empty_fields():
    x = listing(appraisal=1.0, price_1=100.0)
    filled = d.apply(x, {"appraisal": 2.0, "bedrooms": 2, "occupancy": "livre", "price_1": 999.0, "price_2": 50.0}, "edital")
    assert filled == ["bedrooms", "occupancy"]
    assert x.appraisal == 1.0 and x.price_2 is None and x.origin == {"bedrooms": "edital", "occupancy": "edital"}


def test_certificate_of_another_property_is_ignored():
    assert d.apply(listing(matricula="1"), {"matricula": "2", "area_private": 10.0}, "matricula") == []


class Fake:
    def __init__(self, page):
        self.page, self.calls = page, 0

    def get_bytes(self, url):
        self.calls += 1
        return self.page.encode()


def test_enrich_caches_fields_but_no_text(tmp_path):
    client = Fake("<div class='post-content'>Executado: Fulano de Tal. " + SINGLE + "</div>")
    first, second = listing(edital_url="https://example.com/e"), listing(edital_url="https://example.com/e")
    d.enrich([first], client, tmp_path)
    d.enrich([second], client, tmp_path)
    assert client.calls == 1 and first.matricula == second.matricula == "12345"
    assert second.origin["matricula"] == "edital"
    stored = " ".join(p.read_text() for p in tmp_path.rglob("*.json"))
    assert "Fulano" not in stored and "Amostras" not in stored
    json.loads((tmp_path / "urls.json").read_text())


def test_one_bad_document_does_not_stop_the_run(tmp_path):
    class Broken(Fake):
        def get_bytes(self, url):
            if url.endswith("bad"):
                raise ValueError("boom")
            return super().get_bytes(url)

    bad = listing(edital_url="https://example.com/bad")
    good = listing(url="https://example.com/2", edital_url="https://example.com/good")
    d.enrich([bad, good], Broken(f"<body>{SINGLE}</body>"), tmp_path)
    assert good.matricula == "12345" and bad.matricula == ""


def test_round_window_keeps_the_closing_time():
    text = d.fold("Modalidade Abertura Encerramento 1º Leilão 21/01/2027 às 14h 25/01/2027 às 14h "
                  "2º Leilão 25/01/2027 às 14h 27/01/2027 às 14h")
    assert d.rounds(text, None) == {"date_1": "2027-01-25 14:00", "date_2": "2027-01-27 14:00"}


def test_appraisal_prefers_the_updated_value():
    text = d.fold("AVALIO o imóvel em R$ 100.000,00, atualizado para R$ 110.000,00.")
    assert d.appraisal(text) == 110000


def test_cleared_debts_are_not_the_buyers():
    text = d.fold("O imóvel será vendido livre e desembaraçado de débitos de condomínio e IPTU, "
                  "de acordo com o art. 130 do CTN.")
    assert d.debts(text) == {"debt_iptu": "vendedor", "debt_condo": "vendedor"}


def test_case_number_is_not_a_cartorio():
    assert d.cartorio(d.fold("CNM: 089722.2.0210901-11 Serviço Registral de Imóveis")) == ""


def test_broken_ocr_is_not_cached(monkeypatch):
    monkeypatch.setattr(d, "have", lambda *tools: True)
    monkeypatch.setattr(d, "text_layer", lambda pdf: ["", ""])
    monkeypatch.setattr(d, "ocr_page", lambda pdf, page, work: "")
    with pytest.raises(d.Unreadable):
        d.read_pdf(b"%PDF-1.4", d.Budget(60, 10))


def test_ocr_waits_when_the_page_budget_is_spent(monkeypatch):
    monkeypatch.setattr(d, "have", lambda *tools: True)
    monkeypatch.setattr(d, "text_layer", lambda pdf: ["", ""])
    with pytest.raises(d.Deferred):
        d.read_pdf(b"%PDF-1.4", d.Budget(60, 1))


def test_single_decimal_amount_and_split_suites():
    assert d.debt_amounts(d.fold("Débitos de IPTU no valor de R$ 1.234,5, mais acréscimos.")) == {"debt_iptu_amount": 1234.5}
    assert "suites" not in d.rooms(d.fold("duas suítes embaixo e mais duas suítes em cima"))


def test_fire_fee_is_never_the_iptu_debt():
    text = d.fold("O imóvel possui R$6.000,00 de débitos de IPTU em aberto – Certidão expedida. Constam R$360,00 de "
                  "débitos em aberto na inscrição do imóvel junto ao FUNESBOM.")
    assert d.debt_amounts(text) == {"debt_iptu_amount": 6000}
    assert d.debt_amounts(d.fold("Débitos: IPTU: nada consta, Taxa de Incêndio: R$ 360,00.")) == {}
    assert d.debt_amounts(d.fold("Débitos de IPTU e Taxa de Incêndio no valor de R$ 900,00.")) == {}
    assert d.debt_amounts(d.fold("IPTU (inscrição nº 1): R$ 9.000,00; Taxa de Incêndio: R$ 100,00.")) == {
        "debt_iptu_amount": 9000}


@pytest.mark.parametrize("sentence, share, rights", [
    ("Será leiloado 1/3 dos direitos sobre a loja.", 33.33, False),
    ("Leilão de 50% do imóvel penhorado.", 50, False),
    ("Serão vendidos os “Direitos do devedor fiduciário decorrentes do contrato” ao imóvel penhorado.", None, True),
    ("Leilão do direito e ação sobre o apartamento.", None, True),
    ("Leilão do imóvel e sua fração ideal de 1/12 do respectivo terreno.", None, False),
    ("O lance mínimo do leilão é de 50% do valor da avaliação.", None, False),
    ("R-4 Doação de 50% do imóvel.", None, False),
    ("Caso se trate de direito e ação, o leilão observará a lei.", None, False),
])
def test_sale_of_a_part_or_of_rights(sentence, share, rights):
    assert (d.share(d.fold(sentence)), d.rights_only(d.fold(sentence))) == (share, rights)


def test_flags_reach_the_listing():
    x = listing(flags=["acao_judicial"])
    d.apply(x, d.from_edital("Leilão de 50% do imóvel da Rua das Amostras, nº 10, apartamento 201.", x), "edital")
    assert x.share == 50 and x.flags == ["acao_judicial", "fracao"]


def test_building_parking_is_not_the_units():
    assert "parking" not in d.rooms(d.fold("Das 84 vagas que o empreendimento possui, 13 são cobertas."))
    assert "parking" not in d.rooms(d.fold("Edifício com 84 vagas de garagem."))
    assert d.rooms(d.fold("Das 84 vagas do prédio, cabe à unidade 1 vaga de garagem."))["parking"] == 1


def test_two_lots_keep_their_own_debts():
    lot = ("CERTIDÃO (fls. 1): Certifico e dou fé que compareci à Rua das Amostras, nº 10, apartamento {unit}. "
           "AUTO DE AVALIAÇÃO: apartamento {unit} da Rua das Amostras, nº 10, matrícula nº {matricula}.- "
           "AVALIAÇÃO do IMÓVEL: R$ 9.000,00. Débitos do Imóvel: IPTU (inscrição nº 1): R$ {iptu}; Condomínio: R$ {condo}.- ")
    text = (lot.format(unit="404", matricula="11.111", iptu="1.000,00", condo="2.000,00")
            + lot.format(unit="406", matricula="22.222", iptu="3.000,00", condo="4.000,00"))
    f = d.from_edital(text, listing(address="Rua das Amostras, nº 10 - Apto 406"))
    assert (f["matricula"], f["debt_iptu_amount"], f["debt_condo_amount"]) == ("22222", 3000, 4000)


def test_financing_in_an_old_contract_is_not_about_the_auction():
    text = d.fold("Os direitos decorrem do Contrato de Compra e Venda de Imóvel Residencial sem Financiamento.")
    assert d.accepts(text, "financiamento") is None


def test_half_stated_after_an_abbreviation():
    text = d.fold("Leilão, conforme decisão de fls. 451, da fração correspondente a 1/2 (metade) do imóvel.")
    assert d.share(text) == 50


def test_sheet_number_is_not_the_office():
    assert d.cartorio(d.fold("00012345 01 Registro de Imóveis - 9º Ofício")) == ""


def test_office_written_with_a_leading_zero():
    assert d.cartorio(d.fold("certidão do 07º Ofício de Registro de Imóveis")) == "7º Ofício de Registro de Imóveis"


def test_only_the_propertys_own_postcode():
    office = "O leiloeiro atende no endereço físico na Av. Rio Branco, nº 1, Centro, CEP 20.040-006."
    assert d.cep(d.fold(office), listing()) == ""
    assert d.cep(d.fold(office), listing(address="Av. Rio Branco, 1")) == ""
    assert d.cep(d.fold("Imóvel: Rua das Amostras, nº 10, apto 201, Centro, CEP 20000-123. " + office),
                 listing()) == "20000123"
    assert d.cep(d.fold("Imóvel matriculado; endereço do interessado: Rua Outra, 5, CEP 22000-000."), listing()) == ""


@pytest.mark.parametrize("sentence, expected", [
    ("Não é permitida a utilização do FGTS, nem de cartas de crédito.", (None, False)),
    ("Não será aceito financiamento.", (False, None)),
    ("É aceito financiamento.", (True, None)),
    ("Para viabilizar a aquisição, com utilização ou não de financiamento ou saldo de FGTS.", (None, None)),
    ("Caso seja admitido uso de FGTS, será devido o pagamento de 5%.", (None, None)),
    ("Admite-se lances com FGTS ou financiamento, conforme condições de cada imóvel.", (None, None)),
    ("Condições especiais para venda de imóveis rurais (não temos financiamento).", (None, None)),
])
def test_terms_boilerplate_states_nothing(sentence, expected):
    text = d.fold(sentence)
    assert (d.accepts(text, "financiamento"), d.accepts(text, "fgts")) == expected


def test_article_130_as_the_exception():
    text = d.fold("Eventuais débitos pendentes sobre o imóvel correrão por conta do arrematante, com exceção do "
                  "previsto no artigo 130 do Código Tributário Nacional.")
    assert "debt_iptu" not in d.debts(text)


def test_an_expense_cap_is_not_the_appraisal():
    text = d.fold("comissão de 5% sobre o valor da avaliação ou sobre a dívida, a título de ressarcimento, limitado ao "
                  "valor máximo de R$ 10.000,00.")
    assert d.appraisal(text) is None


def test_a_subdivisions_matricula_is_not_the_lots():
    text = ("Lote 5 da Rua das Amostras, nº 10. Registrada na matrícula nº 2.222, e o loteamento registrado sob nº 07, "
            "na mesma matrícula nº 2.222.")
    assert "matricula" not in d.from_edital(text, listing(address="Rua das Amostras, nº 10"))


def test_no_criteria_is_not_no_fgts():
    assert d.accepts(d.fold("Na modalidade SBPE não há critérios específicos para enquadramento, ou FGTS."), "fgts") is None


def test_the_second_date_is_not_the_first():
    text = d.fold("Dia 06/01/2027, em PRIMEIRO LEILÃO. Caso não haja licitante em primeiro leilão, fica designado o dia "
                  "13/01/2027 para o SEGUNDO LEILÃO.")
    assert d.rounds(text, None).get("date_1") != "2027-01-13"


def test_a_matricula_written_with_n_dot_o():
    assert d.matriculas_in(d.fold("constantes na matrícula sob o n.º 1.111 do 2º Ofício")) == ["1111"]


def test_a_suite_listed_apart_leaves_bedrooms_unknown():
    assert "bedrooms" not in d.rooms(d.fold("sala, 01 quarto, 01 suíte, cozinha"))
    assert d.rooms(d.fold("apartamento com 3 quartos, sendo 1 suíte"))["bedrooms"] == 3


def test_iptu_not_yet_due_is_not_a_debt():
    assert d.debt_amounts(d.fold("Débitos de IPTU a vencer no valor de R$ 634,47.")) == {}


def test_debts_paid_out_of_the_price_are_not_the_buyers():
    s = d.fold("Ou seja, na arrematação, o preço tem o condão de satisfazer o crédito tributário e os demais débitos "
               "relativos ao bem (IPTU e Condomínio).")
    assert d.debts(s) == {"debt_iptu": "vendedor", "debt_condo": "vendedor"}


def test_caixas_thousands_of_copies_are_read_only_where_it_matters_and_last(tmp_path):
    asked = []

    class Client(Fake):
        def get_bytes(self, url):
            asked.append(url)
            return super().get_bytes(url)

    caixa = [Listing(source="Caixa", url=f"u{i}", title="", neighbourhood=n, registry_url=f"https://c.br/{i}.pdf")
             for i, n in enumerate(("Bangu", "Leblon"))]
    other = listing(edital_url="https://a.br/e", neighbourhood="Bangu")
    d.enrich([*caixa, other], Client("<p>nada</p>"), tmp_path)
    assert asked == ["https://a.br/e", "https://c.br/1.pdf"]
