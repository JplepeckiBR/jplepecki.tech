import json
from pathlib import Path

from screener.scrapers import bb

FIXTURES = Path(__file__).parent / "fixtures"


def test_cards_and_detail():
    listings = bb.parse_cards(json.loads((FIXTURES / "bb_list.json").read_text(encoding="utf-8"))["lista"])
    x = next(x for x in listings if x.url.endswith("/11787"))
    assert (x.kind, x.city, x.price_1, x.sale, x.direct_sale, x.seller) == (
        "apartamento", "Campos dos Goytacazes", 70_000, "venda_direta", 1, "Banco do Brasil")
    assert x.auctioneer == "Escritório de Leilões"
    bb.parse_detail((FIXTURES / "bb_lot.html").read_text(encoding="utf-8"), x)
    assert (x.address, x.neighbourhood) == ("Rua Raimundo de Farias Brito, 289", "Parque dos Rodoviários")
    assert (x.matricula, x.occupancy) == ("11153", "ocupado")
    assert x.cartorio.startswith("5ª Circunscrição") and x.photos[0].endswith("11787_1.jpg")
    assert x.area_private is None and x.bedrooms is None
