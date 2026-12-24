"""Judicial or extrajudicial only from evidence about this lot, never from boilerplate."""
from pathlib import Path

from screener import documents as d
from screener.scrapers import degrau, leilaopro, zuk
from screener.models import Listing

FIXTURES = Path(__file__).parent / "fixtures"
BOILERPLATE = " Nos direitos sobre imóvel alienado fiduciariamente, leilão extrajudicial ou Lei 9.514."


def test_court_heading_in_a_notice():
    head = "JUSTIÇA DO TRABALHO 2ª VARA DO TRABALHO DE ITABORAÍ ATOrd 0100258-42.2015.5.01.0451."
    assert d.modality(d.fold(head + " x" * 400 + BOILERPLATE)) == "judicial"
    assert d.modality(d.fold("Edital de leilão. " + " x" * 400 + BOILERPLATE)) == ""
    assert d.modality(d.fold("LEILÃO EXTRAJUDICIAL - Lei 9.514/97.")) == "extrajudicial"
    assert d.modality(d.fold("Processo 0100258-42.2015.5.01.0451.")) == ""  # a case number alone is not enough


def test_leilaopro_attached_documents():
    html = (FIXTURES / "leilaopro_lot.html").read_text(encoding="utf-8")
    html = html.replace("extrajudicial", "").replace("9.514", "").replace("Número do Processo", "Número")
    html = html.replace("judicial", "")

    def parse(label):
        doc = f'<div class="documento-item">{label} <a href="/x.pdf">Baixar</a></div>'
        return leilaopro.parse_detail(html + doc,
                                      "https://www.rafaelcoutinho.lel.br/leilao/x/lote_id/1", "Rafael Coutinho", {},
                                      today="2026-12-23").modality

    assert parse("Auto_De_Penhora_100.Pdf") == "judicial"
    assert parse("Edital_Vdc_Instituicoes_Financeiras.pdf") == ""  # no bank named on the page
    html = html.replace('name="description" content="', 'name="description" content="Venda Direta Banco Safra. ')
    assert parse("Edital_Vdc_Instituicoes_Financeiras.pdf") == "extrajudicial"
    assert parse("Matricula_100.Pdf") == ""


def test_zuk_reads_only_the_lot():
    def modality(notes):
        x = Listing(source="Portal Zuk", url="https://x", title="Casa")
        zuk.add_detail(x, "<nav>Alienação Fiduciária</nav><p>Leilões Extrajudiciais alienação fiduciária</p>"
                          f"<p>Descrição do imóvel</p><p>Casa 1.</p><p>Observações</p><p>{notes}</p><p>Documentos</p>")
        return x.modality

    assert modality("Desocupação nos termos do art. 30 da Lei nº 9.514/97.") == "extrajudicial"
    assert modality("Ratificação da propriedade decorrente de alienação fiduciária.") == "extrajudicial"
    assert modality("Consta ação nº 0000001-02.2026.8.19.0001 na 16ª Vara Cível.") == ""


def test_degrau_lot_that_names_its_court():
    html = (FIXTURES / "degrau_lot.html").read_text(encoding="utf-8")
    entry = {"url": "https://x/lote/a/1/", "name": "Apartamento", "city": "Rio de Janeiro", "neighbourhood": "",
             "cep": ""}
    state = dict.fromkeys(("ValorAvaliacao", "Comissao", "StatusLote", "Lote_SubStatus", "IsVendaDireta",
                           "IsJudicial", "IsExtraJudicial", "PracaAtual", "QtdPracas")) | {
        f"{k}{n}Praca": None for k in ("DataHoraEncerramento", "DataHoraAbertura", "ValorMinimoLance")
        for n in ("Primeira", "Segunda", "Terceira")}
    court = '<div class="dg-lote-descricao-info"><strong>Vara: </strong>2ª Vara Cível</div>'
    assert degrau.parse_detail(court + html, entry, state, "Destak Leilões").modality == "judicial"
