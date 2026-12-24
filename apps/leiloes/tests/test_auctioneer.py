import json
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


def test_a_lot_page_with_only_a_heading():
    from screener.scrapers import suporte_eventos

    def lot(own, heading, body=""):
        record = json.dumps({"descricao": own, "leilao": {"titulo": heading}, "valorAvaliacao": 8500000, "valorInicial": 850000})
        return suporte_eventos.parse_detail(
            f"<script>var lote = {record};</script><p>Imagem meramente ilustrativa</p><p>Descrição</p><p>{body}</p>", "https://a.example/1", "A")

    x = lot("APARTAMENTO EM MACAÉ", "PRÉDIO, APARTAMENTO E TERRENO EM MACAÉ")
    assert (x.kind, x.photos_illustrative, x.appraisal) == ("apartamento", True, None)
    assert lot("Direito a uma vaga de garagem", "APARTAMENTO NO MARACANÃ").kind == "apartamento"
    assert lot("2201", "SALAS NO CENTRO DO RIO - AV.TREZE DE MAIO, 13").address == "AV.TREZE DE MAIO, 13"
    x = lot("R$ 850.000,00", "Apartamento", "R. Conselheiro Lafaiete, 15, Apt 402 CEP: 22.081-020")
    assert x.address == "R. Conselheiro Lafaiete, 15, Apt 402"
