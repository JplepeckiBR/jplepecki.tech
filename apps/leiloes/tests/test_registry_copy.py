"""Copies of the matrícula. Texts are invented, in the wording registries use."""
from datetime import date

import pytest

from screener import dedupe, documents as d, export, registry_copy as rc
from screener.models import Listing

TODAY = date(2026, 12, 24)
OLD_ENTRY = "R-3 - 12.345 - PENHORA. O referido e verdade e dou fe. Rio de Janeiro, 28 de maio de 2019. "


def folded(text: str) -> str:
    return d.fold(d.clean(text))


@pytest.mark.parametrize("closing, day", [
    ("Matrícula: 12345 / CNM: 1 / Recibo: 9 / Data da Certidão: 24/09/2026. Valide este documento", "2026-09-24"),
    ("Solicitado por: Fulano - CPF/CNPJ: ***.111.111-** Data: 12/11/2026 15:57:40", "2026-11-12"),
    ("prenotados até o dia anterior. Rio de Janeiro, RJ, 28/09/2026. A presente certidão foi confeccionada", "2026-09-28"),
    ("Data da Certidão: 24/09/2026. Município do Rio de Janeiro", "2026-09-24"),
    ("Certidão emitida em: 23/09/2026 às 15:52:44", "2026-09-23"),
    ("Certidão expedida às 15:29h. JF. Dou fé. Rio de Janeiro, RJ, 16/09/2026. O Oficial.", "2026-09-16"),
    ("do ano de dois mil e vinte e seis (23/07/2026) às 14:59:26. Eu, Fulana", "2026-07-23"),
    ("São Gonçalo 09/10/2026. A Certidão é assinada digitalmente", "2026-10-09"),
])
def test_the_day_a_copy_was_issued(closing, day):
    assert rc.issued(folded(OLD_ENTRY + closing), TODAY) == day


def test_an_entrys_date_is_not_the_copys():
    assert rc.issued(folded(OLD_ENTRY), TODAY) == ""
    # the certificate named here is one that an entry was based on: something later is written after it
    cited = "Certidão emitida em 10/01/2020 pela Prefeitura. AV-4 - 12.345 - CONSTRUÇÃO. Rio de Janeiro, 3 de março de 2025."
    assert rc.issued(folded(cited), TODAY) == ""


def test_a_deadline_after_the_issue_does_not_hide_it():
    assert rc.issued(folded("Data da Certidão: 24/09/2026. Válida até 24/10/2026."), TODAY) == "2026-09-24"
    assert rc.issued(folded("Data da Certidão: 24/09/2027"), TODAY) == "", "not a day to come"


def test_burdens_a_notice_cites():
    text = ("Ônus: consta na Av.4 inalienabilidade; R-5 – Hipoteca em favor do banco; R.7- Penhora: 55ª Vara, processo nº 0100154-03.2023.5.01.0055; "
            "conforme R.11 a alienação fiduciária; AV-16 indisponibilidade; R-18 penhora, cancelada pela AV-19; ")
    assert [(a["act"], a["kind"]) for a in rc.cited(folded(text))] == [
        ("AV-4", "inalienabilidade"), ("R-5", "hipoteca"), ("R-7", "penhora"), ("R-11", "alienacao_fiduciaria"), ("AV-16", "indisponibilidade")]


def test_an_address_or_an_entry_without_a_burden_is_not_one():
    assert rc.cited(folded("Av. 7 de Setembro, 120. R. 24 de Maio, 10. AV-3 construção. Penhora do imóvel.")) == []


NOTICE = ("EDITAL DE LEILÃO. O leiloeiro público fará o leilão do apartamento na Rua das Acácias, 100, apto 201, "
          "matrícula 12.345 do 5º Ofício de Registro de Imóveis. Lance mínimo R$ 500.000,00. O arrematante pagará a comissão do leiloeiro de 5%. ")
SHEET = ("REGISTRO GERAL - LIVRO 2 - Matrícula nº 12.345 - ficha 1. IMÓVEL: apartamento 201 da Rua das Acácias, 100. "
         "R-1-12.345 compra e venda. AV-2-12.345 construção. ")
CLOSING = "R-3-12.345 hipoteca. Extraída nos termos do art. 19 da Lei 6.015. Data da Certidão: 24/09/2026. A presente certidão é cópia do livro 2."


def flat(**kw):
    return Listing(source="Leiloeiro A", url="https://a.br/1", title="", kind="apartamento", city="Rio de Janeiro",
                   address="Rua das Acácias, 100, apto 201", edital_url="https://a.br/edital.pdf", **kw)


def test_a_copy_inside_the_notice():
    pages = [NOTICE, NOTICE, SHEET, CLOSING]
    assert rc.attached([d.fold(p) for p in pages]) == (3, 4)
    x = flat()
    found = d.from_edital("\f".join(pages), x)
    assert (found["registry_page"], found["registry_issued"], found["matricula"]) == (3, "2026-09-24", "12345")
    assert "registry_acts" not in found, "the copy's own history is not what the notice cites"
    d.apply(x, found, "edital")
    record, _ = dedupe.merge([x], "2026-12-24 10:00")
    assert record["registry_url"] == "https://a.br/edital.pdf#page=3"
    assert record["registry_issued"] == "2026-09-24"
    assert "registry_page" not in record


def test_a_notice_alone_and_another_propertys_copy():
    assert rc.attached([d.fold(NOTICE)] * 4) is None
    other = [s.replace("Acácias", "Palmeiras").replace("12.345", "99.999") for s in (SHEET, CLOSING)]
    assert "registry_page" not in d.from_edital("\f".join([NOTICE, *other]), flat())


def test_the_day_belongs_to_the_file_that_is_linked():
    own = flat(registry_url="https://a.br/matricula.pdf", registry_issued="2026-09-24", origin={"registry_issued": "matricula"})
    record, _ = dedupe.merge([own], "2026-12-24 10:00")
    assert (record["registry_url"], record["registry_issued"]) == ("https://a.br/matricula.pdf", "2026-09-24")
    # a file we could not read, beside a copy in the notice whose day we know: the day is not that file's
    mixed = flat(registry_url="https://a.br/matricula.pdf", registry_page=3, registry_issued="2026-09-24", origin={"registry_issued": "edital"})
    assert "registry_issued" not in dedupe.merge([mixed], "2026-12-24 10:00")[0]


def test_what_is_stored_names_nobody():
    found = d.from_matricula(SHEET + "PROPRIETÁRIO: Fulano de Tal, CPF 111.222.333-44. " + CLOSING, flat())
    assert found["registry_issued"] == "2026-09-24"
    assert "ulano" not in str(found) and "111.222" not in str(found)


def test_a_copy_whose_street_was_lost_counts_only_with_the_same_number():
    text = (SHEET + CLOSING).replace("Acácias", "Acnstas")
    assert d.from_matricula(text, flat(matricula="12345")) == {"matricula": "12345", "registry_issued": "2026-09-24"}
    assert d.from_matricula(text, flat(matricula="777")) == {} == d.from_matricula(text, flat())


def test_of_two_copies_the_one_whose_day_is_known():
    known = flat(registry_url="https://a.br/m.pdf", registry_issued="2026-09-24", origin={"registry_issued": "matricula"})
    unread = flat(registry_url="https://b.br/m.pdf")
    unread.source, unread.url = "Leiloeiro B", "https://b.br/1"
    for pair in ([known, unread], [unread, known]):
        assert dedupe.merge(pair, "2026-12-24 10:00")[0]["registry_url"] == "https://a.br/m.pdf"


@pytest.mark.parametrize("text", [
    "Cancelada a R-5 hipoteca.", "Foi cancelada: R-5 penhora.", "Não consta R-5 hipoteca.", "R-5 hipoteca, AV-6 cancelamento da hipoteca.",
    "R-5 hipoteca. AV-7 cancelamento do R-5.", "R-5 hipoteca. AV-7 cancelamento da hipoteca.", "R-5 penhora. O R-5 penhora foi cancelado.",
    "R-5 penhora, desconstituida.", "R-5 hipoteca, sem efeito.", "R-5 hipoteca, quitada.", "R-5 hipoteca. Cancelada.",
    "R-5 hipoteca. Averbado o cancelamento na AV-7.", "Baixadas as penhoras: R-5 penhora; R-6 penhora.", "R-5 hipoteca. Tal ônus já foi objeto de baixa.",
    "R-5 penhora, já foi dada baixa.", "R-5 hipoteca. AV-7 liberação da hipoteca."])
def test_a_burden_that_was_lifted_or_denied_is_not_shown(text):
    assert rc.cited(folded(text)) == []


def test_the_usual_clause_on_who_lifts_burdens_hides_nothing():
    text = "Consta no R-5 penhora. O arrematante providenciará o cancelamento da penhora e dos demais gravames."
    assert rc.cited(folded(text)) == [{"act": "R-5", "kind": "penhora"}]


def test_a_page_of_terms_is_never_a_copy():
    terms = ("Matrícula 12.345, CNM: 123456.2.0012345-67. Consta do R-5-12.345 hipoteca e do R-6-12.345 penhora. A presente certidão. "
             "Débitos de IPTU e condomínio por conta do arrematante.")
    found = d.from_edital("\f".join([NOTICE, terms]), flat())
    assert "registry_page" not in found and found["debt_iptu"] == "comprador"


def test_copies_of_two_lots_in_a_row():
    second = [s.replace("12.345", "22.222").replace("Acácias, 100", "Acácias, 200") for s in (SHEET, CLOSING)]
    assert "registry_page" not in d.from_edital("\f".join([NOTICE.replace("matrícula 12.345 do", "do"), SHEET, CLOSING, *second]), flat())


@pytest.mark.parametrize("text", ["R-1 Certidão emitida em 10/01/2025 pela Prefeitura", "Data da certidão: 10/01/2025 de casamento", "Data da certidão: 10/01/1990"])
def test_the_day_of_another_certificate(text):
    assert rc.issued(folded(text), TODAY) == ""


def test_the_files_own_day_wins_over_the_notices_copy():
    x = flat(registry_url="https://a.br/m.pdf")
    d.apply(x, {"registry_page": 3, "registry_issued": "2026-01-01"}, "edital")
    d.apply(x, {"registry_issued": "2026-09-24"}, "matricula")
    assert dedupe.merge([x], "2026-12-24 10:00")[0]["registry_issued"] == "2026-09-24"


def test_a_kept_day_stays_with_its_own_link():
    old = {"edital_url": "https://a.br/e.pdf", "registry_url": "https://a.br/e.pdf#page=3", "registry_issued": "2026-12-01",
           "origin": {"registry_issued": "edital", "registry_url": "edital"}}
    unread = {("https://a.br/e.pdf", "https://a.br/1")}
    new = {"edital_url": "https://a.br/e.pdf", "registry_url": "https://b.br/other.pdf", "sources": [{"url": "https://a.br/1"}]}
    export._keep_unread(new, old, unread, "2026-12-23", "2026-12-24", False)
    assert "registry_issued" not in new
    same = {"edital_url": "https://a.br/e.pdf", "sources": [{"url": "https://a.br/1"}]}
    export._keep_unread(same, old, unread, "2026-12-23", "2026-12-24", False)
    assert (same["registry_url"], same["registry_issued"]) == (old["registry_url"], "2026-12-01")


def test_a_sheets_own_history_is_not_what_the_notice_cites():
    for word in ("conforme edital", "leilões negativos"):
        sheet = SHEET + f"R-4-12.345 penhora, {word}. "
        assert "registry_acts" not in d.from_edital("\f".join([NOTICE, sheet, CLOSING]), flat())


def test_a_lien_is_spent_once_the_creditor_owns_the_property():
    text = "R-5 alienação fiduciária. R-6 penhora. AV-9 consolidação da propriedade em nome do credor."
    assert rc.cited(folded(text)) == [{"act": "R-6", "kind": "penhora"}]
