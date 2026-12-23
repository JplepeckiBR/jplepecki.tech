from pathlib import Path

import httpx
import pytest

from screener.http import Blocked, Client
from screener.scrapers import emgea

FIXTURES = Path(__file__).parent / "fixtures"


def test_rows():
    listings, total = emgea.parse((FIXTURES / "emgea.html").read_text(encoding="utf-8"))
    assert (len(listings), total) == (2, 3)  # the third row is in another state
    x = listings[0]
    assert (x.kind, x.city, x.neighbourhood, x.cep) == ("apartamento", "Rio de Janeiro", "Méier", "20735230")
    assert (x.address, x.complement) == ("RUA PAULO SILVA ARAUJO, 201", "Apto 407")
    assert (x.appraisal, x.price_1, x.area_private, x.area_total) == (440_000, 396_000, 81, 81)
    assert (x.occupancy, x.sale, x.seller, x.bedrooms, x.parking) == ("ocupado", "venda_direta", "Emgea", None, None)
    assert x.url == "https://www.emgea.gov.br/imoveis/Detalhe/154"


def test_suspended_sales_are_not_listed(tmp_path):
    page = (FIXTURES / "emgea.html").read_bytes()
    notice = "<p>A Emgea informa que as ofertas públicas de imóveis não de uso\n encontram-se temporariamente suspensas</p>"

    def answer(request):
        if request.url.path == "/robots.txt":
            return httpx.Response(404)
        return httpx.Response(200, content=page if request.url.path == "/imoveis" else notice.encode())

    client = Client(cache_dir=tmp_path, delay=0)
    client.http = httpx.Client(transport=httpx.MockTransport(answer))
    with pytest.raises(Blocked, match="suspendeu"):
        emgea.scrape(client)
