"""A minimum the seller may refuse: flagged where the site says so, and never above the suggested value."""
import html
import json

import pytest

from screener import dedupe
from screener.models import Listing
from screener.scrapers import d1lance, sold

NOW = "2026-12-24 12:00"


def offer(price, lowest, text="Venda Condicional: Valor de venda sob aprovação do vendedor", modality="Tomada de preço"):
    return {"id": 1, "price": price, "endDate": "2027-01-30 17:00:00", "auction": {"modalityDesc": modality},
            "offerDetail": {"currentMinBid": lowest},
            "product": {"shortDesc": "Casa em Niterói/RJ", "detailedDescription": f"<p>{text}</p>"}}


@pytest.mark.parametrize("price,lowest,published,suggested", [
    (329000, 280000, 280000, 329000), (329000, 0.01, 329000, None), (329000, 400000, 329000, None),
    (329000, 329000, 329000, None)])
def test_the_minimum_is_never_above_the_suggested_value(price, lowest, published, suggested):
    x = sold.parse(offer(price, lowest))
    assert (x.price_1, x.price_suggested) == (published, suggested)
    assert "sujeito_aprovacao" in x.flags
    record, _ = dedupe.merge([x], NOW)
    assert record["price"] == published and record.get("price_suggested") == suggested
    assert record["price"] <= record.get("price_suggested", record["price"])


def test_conditional_bids_say_it_too():
    text = "Lances condicionais, sujeitos à aprovação da comitente vendedora"
    assert "sujeito_aprovacao" in sold.parse(offer(419300, 0, text, "Leilão")).flags


def test_no_flag_where_the_site_does_not_say_so():
    assert "sujeito_aprovacao" not in sold.parse(offer(329000, 280000, "Casa com quintal")).flags


def test_another_offers_price_is_not_the_one_that_may_be_refused():
    one = Listing("Sold", "https://a.example/1", "t", price_1=280000, direct_sale=1, sale="venda_direta",
                  flags=["sujeito_aprovacao"], price_suggested=329000)
    other = Listing("Mega Leilões", "https://b.example/1", "t", price_1=200000, date_1="2027-01-10 10:00")
    record, _ = dedupe.merge([one, other], NOW)
    assert ("sujeito_aprovacao" in record.get("flags", [])) == (record["price"] == 280000)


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
