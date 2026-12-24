import pytest

from datetime import date

from screener import dedupe, documents, fields, legal, text, geo, export
from screener.models import Listing
from screener.scrapers import paulobotelho, sindicato, suporte_next

NOW = "2026-12-24 10:00"


def _ad(**kw):
    return Listing(source=kw.pop("source", "Sindicato dos Leiloeiros RJ"), url=kw.pop("url", "https://x.example/1"),
                   title="Lote", kind="apartamento", city="Rio de Janeiro", neighbourhood="Copacabana",
                   address="Rua das Amostras, 10, apartamento 101", **kw)


def _merged(*ads):
    return dedupe.merge(list(ads), NOW)[0]


def test_a_pending_appeal_is_read_only_when_stated():
    assert fields.flags("Constam recursos pendentes de julgamento – processos nos listados.") == ["recurso_pendente"]
    for text in ("Dos autos não consta recursos ou causa pendente de julgamento.",
                 "Não constam nos autos recursos pendentes de julgamento.",
                 "Caso haja recurso pendente, a venda poderá ser desfeita.",
                 "Ônus, gravames, recursos e/ou processos pendentes: de acordo com as certidões anexadas."):
        assert fields.flags(text) == [], text


def test_one_lawsuit_is_one_warning_and_two_are_two():
    same = "Ciência da ação judicial, na qual constam recursos pendentes de julgamento."
    assert fields.flags(same) == ["recurso_pendente"]
    apart = "Existência de ação judicial. Constam recursos pendentes de julgamento."
    assert sorted(fields.flags(apart)) == ["acao_judicial", "recurso_pendente"]
    other = _ad(source="Banco do Brasil", url="https://x.example/2", flags=["acao_judicial"])
    assert _merged(_ad(flags=["recurso_pendente"]), other)["flags"] == ["acao_judicial", "recurso_pendente"]
    x = _ad(flags=["acao_judicial"])
    documents.apply(x, {"flags": ["recurso_pendente"]}, "edital")
    assert x.flags == ["acao_judicial", "recurso_pendente"]


def test_an_inalienability_clause_counts_until_it_is_lifted():
    bound = "o imóvel desta matrícula acha-se gravado com as cláusulas de Inalienabilidade e impenhorabilidade."
    assert fields.flags(bound) == ["inalienabilidade"]
    assert fields.flags("Ônus: consta na AV.3 inalienabilidade e incomunicabilidade.") == ["inalienabilidade"]
    assert fields.flags(bound + " AV-5: cancelamento das cláusulas restritivas.") == []
    assert legal.warnings("doacao com as clausulas de inalienabilidade", registry=True) == ["inalienabilidade"]


def test_a_claim_to_possession_never_stands_beside_vacant():
    text = "A intimação ocorreu porque o interessado alegou a manutenção na posse do imóvel."
    assert fields.flags(text) == ["posse_disputada"]
    assert fields.flags("Cabe ao comprador promover a reintegração de posse do imóvel.") == []
    assert "occupancy" not in _merged(_ad(flags=["posse_disputada"], occupancy="livre"))
    assert _merged(_ad(flags=["posse_disputada"], occupancy="ocupado"))["occupancy"] == "ocupado"


def test_an_appraisal_to_be_updated():
    assert fields.flags("OBS.: A referida avaliação será atualizada na data do Leilão.") == ["avaliacao_atualizada"]
    assert fields.flags("O valor do lance será atualizado na data do pagamento.") == []


def test_seized_rights_and_a_seized_part():
    head = "Matrícula 1. IMÓVEL: sala 1 da Rua das Amostras, 10. PENHORA EM 1º GRAU DOS DIREITOS à compra do imóvel."
    lot = Listing(source="s", url="u", title="t", address="Rua das Amostras, 10")
    assert documents.from_matricula(head, lot)["flags"] == ["direitos"]
    assert "flags" not in documents.from_matricula(head + " Penhora em 2º grau do imóvel.", lot)
    registry = ("Matrícula 1. IMÓVEL: sala 1 da Rua das Amostras, 10. R-9 penhora: fica registrada a penhora da parte "
                "ideal correspondente a 1/3 do imóvel objeto desta matrícula.")
    found = documents.from_matricula(registry, Listing(source="s", url="u", title="t", address="Rua das Amostras, 10"))
    assert found["flags"] == ["penhora_parcial"]


def test_a_tax_total_beside_another_registration_is_not_this_lots():
    pasted = ("Espelho de IPTU cuja inscrição é nº 1.111.111-1. Inscrito na prefeitura sob o nº 2.222222-2. "
              "Apresenta débitos de IPTU nos exercícios de 2021 a 2026, perfazendo o total de R$ 7.000,00.")
    assert legal.foreign_amounts(pasted) == {7000.0}
    assert fields.fill(_ad(), pasted).debt_iptu_amount is None
    own = pasted.replace("2.222222-2", "1.111.111-1")
    assert fields.fill(_ad(), own).debt_iptu_amount == 7000.0


def test_old_debts_the_buyer_does_not_pay():
    for text, both in (
            ("sub-rogando-se os débitos fiscais e de caráter propter-rem no respectivo preço", True),
            ("O condomínio outorgará, em favor do arrematante, quitação do débito condominial da unidade pelo produto "
             "do leilão.", False)):
        found = documents.debts(documents.fold(text))
        assert found["debt_condo"] == "vendedor" and (found.get("debt_iptu") == "vendedor") == both, text


def test_a_rooftop_the_court_officer_calls_a_room_is_an_office():
    notice = "Encontrei a cobertura fechada, tendo sido informado que a sala está desocupada."
    assert paulobotelho._is_an_office("Avenida das Amostras, 10, cobertura 02", notice)
    assert not paulobotelho._is_an_office("Rua das Amostras, 10, apartamento 101", notice)


def test_a_misprinted_year_does_not_keep_a_past_auction_open():
    body = "leilão no dia 14.12.202, às 13h, ou no dia 16.12.202, no mesmo horário"
    assert sindicato.misprinted_and_past(body, "2026-11-20", date(2026, 12, 24))
    assert not sindicato.misprinted_and_past(body, "2026-11-20", date(2026, 12, 15))
    assert not sindicato.misprinted_and_past("leilão no dia 14.12.2026", "2027-01-20", date(2027, 1, 21))


def test_gustavos_lot_page_links_its_notice_and_matricula():
    x = Listing(source="Gustavo Lourenço", url="https://x.example/lote/1", title="t")
    suporte_next.detail(x, '<a href="https://files.example/a.pdf">Ver Edital</a><a href="/b.pdf">RGI.pdf</a>')
    assert (x.edital_url, x.registry_url) == ("https://files.example/a.pdf", "https://x.example/b.pdf")


def _comprei(**portal):
    offered = _ad(source="Grupo Lance", price_1=900000.0, price_2=450000.0, comprei=True, **portal)
    today = _ad(source="Leiloeiro Público", url="https://x.example/2", price_1=450000.0, direct_sale=1,
                sale="venda_direta", current_price=True, comprei=True)
    return offered, today


def test_a_comprei_offer_with_one_price_takes_the_earliest_day_a_copy_gives():
    portal, today = _comprei(date_1="2027-02-06 08:00")
    portal.price_1, portal.price_2 = 450000.0, None
    other = _ad(source="Schulmann Leilões", url="https://x.example/3", price_1=450000.0, direct_sale=1,
                date_1="2027-01-23 08:00", comprei=True)
    record = _merged(portal, today, other)
    assert record["rounds"] == [{"n": 1, "date": "2027-01-23 08:00", "min": 450000.0}]
    assert record["sale"] == "venda_direta" and "data_divergente" in record["flags"]


def test_a_comprei_offer_with_two_phases_shows_todays_price_and_both():
    portal, today = _comprei(date_1="2027-01-07 08:00", date_2="2027-02-06 08:00", start_1="2027-01-06 12:00")
    record = _merged(portal, today)
    assert record["rounds"] == [{"n": 1, "date": "2027-01-07 08:00", "start": "2027-01-06 12:00", "min": 900000.0},
                                {"n": 2, "date": "2027-02-06 08:00", "min": 450000.0}]
    assert (record["sale"], record["price"], record["price_round"]) == ("venda_direta", 900000.0, 1)
    assert "preco_divergente" not in (record.get("flags") or [])


def test_after_the_first_phase_the_second_is_current():
    portal, today = _comprei(date_1="2026-12-01 08:00", date_2="2027-02-06 08:00")
    record = _merged(portal, today)
    assert (record["price"], record["price_round"], len(record["rounds"])) == (450000.0, 2, 2)


def test_two_ads_of_one_phase_are_one_round():
    ad, today = _comprei(date_1="2027-01-21 08:00")
    ad.price_1, ad.price_2 = 450000.0, None
    record = _merged(ad, today)
    assert record["rounds"] == [{"n": 1, "date": "2027-01-21 08:00", "min": 450000.0}]


def test_an_older_auction_in_another_case_gives_a_warning_and_no_figures():
    same = dict(matricula="54815", cartorio="5º Ofício de Registro de Imóveis")
    now = _ad(case_number="0000001-11.2020.8.19.0001", price_1=900000.0, date_1="2027-02-02 13:00", **same)
    old = _ad(url="https://x.example/2", case_number="0000002-22.2004.8.19.0001", price_1=800000.0,
              date_1="2026-11-30 12:00", **same)
    record = _merged(now, old)
    assert "outro_leilao" in record["flags"] and "price_1" not in record["sources"][1]
    other_office = _ad(url="https://x.example/3", case_number="0000002-22.2004.8.19.0001", price_1=800000.0,
                       date_1="2026-11-30 12:00", matricula="54815", cartorio="2º Ofício de Registro de Imóveis")
    assert "outro_leilao" not in (_merged(now, other_office).get("flags") or [])


def test_residents_only_away_still_live_there():
    said = "Fui informada pelo Sr. Fulano, porteiro, que os moradores encontram-se viajando, o local fechado."
    assert text.occupancy(said) == "ocupado"
    assert text.occupancy("O porteiro informou que os moradores estavam viajando há muito tempo.") == "ocupado"
    assert text.occupancy("O porteiro informou que o apartamento está fechado.") == "desconhecido"
    assert text.occupancy("Sendo informado pelo porteiro que a cobertura está alugada.") == "ocupado"


def test_a_lost_digit_in_the_house_number():
    x = _ad()
    x.address = "Avenida das Amostras, nº 208, cob. 301"
    found = documents.from_report("Cobertura na Avenida das Amostras nº 1208. O imóvel possui 313 metros quadrados.", x)
    documents.apply(x, found, "laudo")
    assert x.address.startswith("Avenida das Amostras, nº 1208") and x.area_total == 313


def test_an_asset_freeze_is_not_the_sales_case():
    assert fields.case_number("Av.17. INDISPONIBILIDADE, processo 0000001-11.2010.5.10.0015.") == ""


def test_a_frozen_share_with_no_seizure_of_the_whole():
    held = "penhora sobre 63,70% do imovel, para garantia da divida"
    assert legal.warnings(held, registry=True) == ["penhora_parcial"]
    assert legal.warnings(held + " r-20 penhora do imovel", registry=True) == []


def test_pending_possession_suits_and_an_appraisal_updated_on_the_day():
    suits = "Ação judicial - reintegração de posse - proc. Nº 1 em trâmite; Ação judicial - usucapião - em trâmite."
    assert fields.flags(suits) == ["posse_disputada"]
    said = "Avalio o imóvel pelo valor de R$ 680.000,00, que será atualizado no dia do pregão."
    assert fields.flags(said) == ["avaliacao_atualizada"]


def test_the_half_a_court_puts_up():
    said = "a fração correspondente a 1/2 (metade) do imóvel penhorado conforme termo de penhora"
    assert fields.share_on_sale(said) == 50 and documents.share(documents.fold(said)) == 50
    assert _merged(_ad(share=50.0, flags=["fracao", "penhora_parcial"]))["flags"] == ["fracao"]


def test_a_kept_vacant_is_dropped_beside_a_claim(tmp_path):
    from screener import export
    record = {"id": "a", "flags": ["posse_disputada"], "occupancy": "livre", "sources": [{"name": "s", "url": "u"}]}
    opened, _ = export.assemble([record], [], tmp_path, {}, NOW)
    assert "occupancy" not in opened[0]


def test_a_notice_with_no_street_is_the_auctioneers_own_lot():
    same = dict(auctioneer="Leiloeiro Exemplo", appraisal=90000.0, price_1=90000.0, price_2=72000.0, share=50.0,
                date_1="2027-02-02 12:00")
    notice = _ad(source="Sindicato dos Leiloeiros RJ", url="https://x.example/2", **same)
    notice.address = ""
    own = _ad(source="Portella Leilões", **same)
    assert len(dedupe.groups([own, notice])) == 1
    other = _ad(source="Portella Leilões", url="https://x.example/3", **same)
    other.address = ""
    assert len(dedupe.groups([own, other])) == 2


def test_an_updated_appraisal_leaves_the_published_minimums():
    said = ("VALOR atribuido ao imovel: r$ 178.000,00 (cento e setenta e oito mil reais), sendo atualizado na data "
            "de expedicao do presente edital para r$ 194.598,37")
    old, new = legal.restated(documents.fold(said))
    x = _ad(appraisal=178000.0, price_1=178000.0, price_2=143000.0)
    legal.restate(x, old, new)
    assert (x.appraisal, x.price_1, x.price_2) == (194598.37, 178000.0, 143000.0)
    assert x.flags == ["preco_divergente"]


@pytest.mark.parametrize("said", [
    "O valor da avaliação não será atualizado na data do leilão.",
    "Imóvel avaliado em R$ 500.000,00. O débito da execução será atualizado até a data do leilão.",
    "Conforme a avaliação, o condomínio devido será atualizado no dia do leilão.",
])
def test_no_update_of_the_appraisal_is_read_into_a_denial_or_a_debt(said):
    assert "avaliacao_atualizada" not in fields.flags(said)


def test_only_a_quarter_seized():
    said = "fica penhorado tão somente a proporção de 25% do imóvel objeto desta matrícula"
    assert legal.warnings(documents.fold(said), registry=True) == ["penhora_parcial"]


def test_an_older_auction_is_found_when_the_lead_states_no_case():
    same = dict(matricula="3246", cartorio="7º Ofício de Registro de Imóveis")
    lead = _ad(source="Leiloeiro Exemplo", price_1=900000.0, date_1="2027-03-01 14:00", **same)
    notice = _ad(url="https://x.example/2", case_number="0000001-11.2014.8.19.0001", price_1=900000.0,
                 date_1="2027-03-01 14:00", **same)
    old = _ad(url="https://x.example/3", case_number="0000002-22.1995.8.19.0001", price_1=900000.0,
              date_1="2026-11-30 14:00", **same)
    assert "outro_leilao" in _merged(lead, notice, old)["flags"]


def test_a_copy_of_comprei_s_moving_day_is_no_deadline():
    portal = _ad(source="Grupo Lance", price_1=450000.0, date_1="2027-03-16 10:00", comprei=True)
    copy = _ad(source="Schulmann Leilões", url="https://x.example/3", price_1=450000.0, direct_sale=1,
               date_1="2026-12-28 23:59", comprei=True)
    today = _ad(source="Leiloeiro Público", url="https://x.example/2", price_1=450000.0, direct_sale=1,
                current_price=True, comprei=True, rolling="2026-12-28")
    assert _merged(portal, copy, today)["rounds"][0]["date"] == "2027-03-16 10:00"


def test_an_ended_phase_the_platform_contradicts_is_not_published():
    copy, today = _comprei(date_1="2026-07-22 08:00", date_2="2027-02-21 10:00")
    today.price_1 = 900000.0
    record = _merged(copy, today)
    assert record["price"] == 900000.0 and len(record["rounds"]) == 1


def test_a_listed_sale_stays_open_after_its_dated_phases():
    copy, today = _comprei(date_1="2026-11-01 08:00", date_2="2026-12-01 08:00")
    assert dedupe.merge([copy, today], NOW)[1]


def test_the_higher_price_stands_while_sources_disagree_on_the_phase():
    portal, today = _comprei(date_1="2026-12-28 08:00", date_2="2027-01-27 08:00", start_1="2026-12-27 12:00")
    other = _ad(source="Rafael Coutinho", url="https://x.example/3", price_1=900000.0, price_2=450000.0,
                date_1="2026-12-14 08:00", date_2="2027-01-14 08:00")
    record = _merged(portal, today, other)
    assert (record["price"], record["price_round"]) == (900000.0, 1)
    assert [r["date"] for r in record["rounds"]] == ["2026-12-28 08:00", "2027-01-14 08:00"]


def test_stated_openings_and_ends_win_over_a_bare_auction_date():
    portal, today = _comprei(date_1="2027-01-02 08:00", date_2="2027-02-03 08:00", start_1="2027-01-01 12:00",
                             start_2="2027-01-02 08:00")
    bare = _ad(source="Rafael Coutinho", url="https://x.example/3", price_1=900000.0, price_2=450000.0,
               date_1="2027-01-11 08:00", date_2="2027-02-11 08:00")
    record = _merged(portal, today, bare)
    assert [(r["date"], r.get("start")) for r in record["rounds"]] == [
        ("2027-01-02 08:00", "2027-01-01 12:00"), ("2027-02-03 08:00", "2027-01-02 08:00")]
    assert "data_divergente" in record["flags"]


def test_a_first_phase_one_ad_still_runs_keeps_the_date_warning():
    portal, today = _comprei(date_1="2027-01-02 08:00", date_2="2027-02-03 08:00", start_1="2027-01-01 12:00")
    bare = _ad(source="Rafael Coutinho", url="https://x.example/3", price_1=900000.0, price_2=450000.0,
               date_1="2027-01-11 08:00", date_2="2027-02-03 08:00")
    record = dedupe.merge([portal, today, bare], "2027-01-05 01:00")[0]
    assert record["price"] == 450000.0 and "data_divergente" in record["flags"]
    later = dedupe.merge([portal, today, bare], "2027-01-12 01:00")[0]
    assert "data_divergente" not in later.get("flags", [])


def test_no_drop_below_the_floor_is_promised():
    portal, today = _comprei(date_1="2027-01-07 08:00", date_2="2027-02-06 08:00")
    today.price_1 = 600000.0
    record = _merged(portal, today)
    assert [r["min"] for r in record["rounds"]] == [900000.0, 600000.0] and "preco_divergente" in record["flags"]


def test_an_appraisal_above_a_direct_sales_opening_is_no_phase():
    x = _ad(source="Paulo Botelho", appraisal=800000.0, price_1=800000.0, price_2=400000.0, direct_sale=1,
            sale="venda_direta", date_1="2027-02-17 14:00", date_2="2027-02-18 14:00")
    record = _merged(x)
    assert record["rounds"] == [{"n": 1, "date": "2027-02-18 14:00", "min": 400000.0}] and record["price"] == 400000.0


def test_burdens_on_the_registry_are_not_debts():
    portal = ("A compra de bens no Comprei é causa originária de aquisição de propriedade, portanto, o comprador recebe "
              "o bem desembaraçado e livre de ônus em registro público, salvo disposição judicial em sentido diverso, "
              "conforme art. 130 do CTN e art. 908, §1º do CPC.")
    assert fields.debts(portal) == {} and documents.debts(documents.fold(portal)) == {}


def test_art_130_and_municipal_taxes_cover_taxes_only():
    for text in ("o comprador recebe o bem desembaraçado e livre de ônus em registro imobiliário. Eventuais créditos "
                 "subrogam-se no preço da arrematação (art. 130, parágrafo único, do CTN)",
                 "Determino que os débitos correspondentes às taxas municipais e IPTU existentes serão sub-rogados no "
                 "preço da arrematação"):
        assert documents.debts(documents.fold(text)) == {"debt_iptu": "vendedor"}, text


@pytest.mark.parametrize("given,city", [
    ("Rio de Janeiro/RJ", "Rio de Janeiro"), ("RIO DE JANEIRO - RJ", "Rio de Janeiro"), ("Niterói (RJ)", "Niterói"),
    ("Niterói/SP", ""), ("Cabo Frio - MG", ""), ("São Paulo/RJ", "")])
def test_a_city_may_carry_the_states_mark(given, city):
    assert geo.canonical_city(given) == city


def test_no_city_outside_the_state_is_published(caplog):
    records = [{"city": "Curitiba", "sources": [{"name": "Exemplo"}]}, {"city": "NITEROI - RJ", "sources": []}]
    for record in records:
        export._check_city(record)
    assert "city" not in records[0] and records[1]["city"] == "Niterói" and "Exemplo" in caplog.text
