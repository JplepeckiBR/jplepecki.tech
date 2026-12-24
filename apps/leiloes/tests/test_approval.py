"""A minimum the seller may refuse: flagged where the site says so, and never above the suggested value."""
import html
import json

import pytest

from screener import dedupe, legal, text
from screener.models import Listing
from screener.scrapers import d1lance, sold

NOW = "2026-12-24 12:00"


def offer(price, lowest, text="Venda Condicional: Valor de venda sob aprovação do vendedor", modality="Tomada de preço"):
    return {"id": 1, "price": price, "endDate": "2027-01-30 17:00:00", "auction": {"modalityDesc": modality},
            "offerDetail": {"currentMinBid": lowest},
            "product": {"shortDesc": "Casa em Niterói/RJ", "detailedDescription": f"<p>{text}</p>"}}


@pytest.mark.parametrize("lowest", [280000, 0.01, 400000])
def test_sold_publishes_the_price_of_its_page_whatever_the_api_reserves(lowest):
    x = sold.parse(offer(329000, lowest))
    assert (x.price_1, x.price_suggested) == (329000, None)
    record, _ = dedupe.merge([x], NOW)
    assert record["price"] == 329000 and "price_suggested" not in record
    assert "sujeito_aprovacao" in record["flags"]


def test_conditional_bids_say_it_too():
    text = "Lances condicionais, sujeitos à aprovação da comitente vendedora"
    assert "sujeito_aprovacao" in sold.parse(offer(419300, 0, text, "Leilão")).flags


def test_no_flag_where_the_site_does_not_say_so():
    assert "sujeito_aprovacao" not in sold.parse(offer(329000, 0, "Casa com quintal")).flags


def direct(**kwargs):
    return Listing("D1Lance", "https://a.example/1", "Casa", city="Niterói", price_1=16000, price_suggested=20000,
                   direct_sale=1, sale="venda_direta", flags=["sujeito_aprovacao"], **kwargs)


def vip(price=20000, **kwargs):
    return Listing("LeilãoVip", "https://b.example/1", "Casa", city="Niterói", price_1=price, direct_sale=1,
                   sale="venda_direta", **kwargs)


@pytest.mark.parametrize("order", [1, -1])
@pytest.mark.parametrize("richer", ["direct", "vip"])
def test_another_site_at_the_suggested_value_does_not_disagree(order, richer):
    more = {"appraisal": 30000, "bedrooms": 2, "cep": "24000000", "seller": "Banco X S.A."}
    ads = [direct(**(more if richer == "direct" else {})), vip(**(more if richer == "vip" else {}))]
    record, _ = dedupe.merge(ads[::order], NOW)
    assert record["price"] == 16000 and record["price_suggested"] == 20000
    assert record["flags"] == ["sujeito_aprovacao"]
    assert [(s["name"], s["price_1"]) for s in record["sources"]] == [("D1Lance", 16000), ("LeilãoVip", 20000)]


def test_a_third_figure_still_disagrees():
    record, _ = dedupe.merge([direct(), vip(25000)], NOW)
    assert "preco_divergente" in record["flags"]


def test_the_flag_fills_no_place_in_the_ranking():
    plain = Listing("Sold", "https://a.example/1", "t")
    flagged = Listing("Sold", "https://a.example/1", "t", flags=["sujeito_aprovacao"], price_suggested=5)
    assert dedupe._facts(plain) == dedupe._facts(flagged)


@pytest.mark.parametrize("said,frozen", [
    ("Imóvel com gravame/penhora/indisponibilidade averbada na matrícula. Regularização por conta do adquirente.", False),
    ("Eventual indisponibilidade averbada na matrícula, por conta do arrematante.", False),
    ("Gravame, penhora ou indisponibilidade averbada na matrícula, por conta do adquirente.", False),
    ("Consta indisponibilidade averbada na matrícula, cuja baixa corre por conta do arrematante.", True)])
def test_only_a_definite_freeze_is_one(said, frozen):
    assert ("indisponibilidade" in legal.warnings(text.norm(said))) == frozen


def direct_page(suggested, lowest, words="O vendedor não é obrigado a aceitar a maior oferta."):
    lot = {"titulo_lote": "Casa em Niterói", "modalidade": {"nome": "Venda Direta"},
           "venda_direta": {"valor_sugerido": suggested, "minimo": lowest}}
    snapshot = html.escape(json.dumps({"data": {"lote": lot}}), quote=True)
    return f'<body><div wire:key="sidebar-7" wire:snapshot="{snapshot}"></div><p>{words}</p></body>'


@pytest.mark.parametrize("suggested,lowest,published,shown", [
    (20000, 16000, 16000, 20000), (20000, None, 20000, None), (20000, 25000, 20000, None)])
def test_d1lance_publishes_the_lowest_offer_taken(suggested, lowest, published, shown):
    x = d1lance.parse_detail(direct_page(suggested, lowest), "https://d1lance.com.br/lote/x/7")
    assert (x.price_1, x.price_suggested) == (published, shown)
    assert "sujeito_aprovacao" in x.flags
    quiet = d1lance.parse_detail(direct_page(suggested, lowest, ""), "https://d1lance.com.br/lote/x/7")
    assert "sujeito_aprovacao" not in quiet.flags
