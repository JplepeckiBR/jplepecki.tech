from screener.models import Listing
from screener.scrapers import auctioneer


def lot(title, **kw):
    return Listing(source="x", url="https://example.org", title=title, address=title, date_1="2099-01-01 10:00", **kw)


def test_other_states_are_dropped():
    assert auctioneer.complete(lot("Terreno em Ressaquinha (MG)")) is None
    assert auctioneer.complete(lot("SC - Terreno na Praia de Penha")) is None
    assert auctioneer.complete(lot("Apartamento na Penha - RJ")) is not None


def test_fraction_in_title_and_located_at():
    x = auctioneer.complete(lot("1/8 Estrada Exemplo, 30, Freguesia"), "Casa sita à Rua Exemplo")
    assert x.share == 12.5
    assert x.description == ""
    assert auctioneer.kind("Imóvel sítio à Rua Exemplo") != "rural"


def test_property_filter():
    assert auctioneer.is_property("APT BARRA - 116M²")
    assert not auctioneer.is_property("CAMINHÃO IVECO")
