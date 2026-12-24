import json

from screener.scrapers import suporte


def page(phases: str, lote: dict, description: str = "Rua das Amostras, 10, Angra dos Reis/RJ", deadline="2027-08-14 23:59:59"):
    lot = {"titulo": "Terreno em Angra dos Reis", "descricao": f"<p>{description}</p>"} | lote
    auction = {"vendaDireta": True, "dataLimitePropostas": {"date": deadline}}
    return (f"<script>var lote = {json.dumps(lot)};\nvar leilao = {json.dumps(auction)};</script>"
            f"<p>{phases}</p>")


def parse(html):
    return suporte.parse_detail(html, "https://a.example/1", "Rymer Leilões")


def test_two_proposal_phases_keep_the_first_one_as_round_1():
    x = parse(page("Data limite para proposta 1ª fase 24/10/2020 às 8h 2ª fase 14/08/2027",
                   {"valorInicial": 450000, "valorInicial2": 450000}))
    assert (x.date_1, x.price_1) == ("2020-10-24 08:00", 450000)
    assert (x.date_2, x.price_2) == ("2027-08-14 23:59", 450000)


def test_a_finished_phase_with_no_recorded_minimum_has_none():
    x = parse(page("1ª fase 02/05/2020 às 8h 2ª fase 14/08/2027", {"valorInicial": 100000, "valorInicial2": 0}))
    assert (x.date_1, x.price_1, x.price_2) == ("2020-05-02 08:00", None, 100000)


def test_the_day_proposals_open_is_not_a_deadline():
    x = parse(page("", {"valorInicial": 4500000},
                   "Rua das Amostras, 115. Este anúncio deverá ser liberado para habilitação de proposta no dia 01/01/2027",
                   "2027-01-01 23:59:59"))
    assert (x.date_1, x.date_2, x.price_1) == ("", "", 4500000)


def test_a_comprei_direct_sale_of_seized_goods_is_judicial():
    html = page("", {"valorInicial": 430000},
                "Rua das Amostras, 16, Cabo Frio/RJ. Lances em https://comprei.pgfn.gov.br/anuncio/1 Em geral, os bens "
                "estão penhorados em processos judiciais.")
    html = html.replace('"vendaDireta": true', '"vendaDireta": true, "judicial": false')
    assert parse(html).modality == "judicial"
