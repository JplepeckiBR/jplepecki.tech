from pathlib import Path

import httpx

from screener.http import Client
from screener.scrapers import caixa

FIXTURE = Path(__file__).parent / "fixtures" / "caixa.csv"


def client(tmp_path, text):
    c = Client(cache_dir=tmp_path, delay=0)
    c.http = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(
        404, text="") if r.url.path == "/robots.txt" else httpx.Response(200, content=text)))
    return c


def test_fields():
    rows = caixa.parse(FIXTURE.read_text(encoding="latin-1"))
    x = rows[0]
    assert (x.address, x.complement) == ("RUA DE CIRCULACAO INTERNA, N. 81", "CS 08")
    assert (x.area_total, x.area_private, x.area_land, x.bedrooms, x.parking) == (58.46, 58.46, 190, 2, None)
    assert (x.kind, x.sale, x.seller, x.financing) == ("casa", "venda_online", "Caixa", False)
    assert rows[1].area_total is None  # 0.00 in the file means not stated


def test_live_list_is_used_when_served(tmp_path):
    listings, total, note = caixa.scrape(client(tmp_path, FIXTURE.read_bytes()))
    assert total == len(listings) > 30 and note == "arquivo da Caixa de 21/12/2026"


def test_captcha_falls_back_to_the_committed_file(tmp_path, monkeypatch):
    monkeypatch.setattr(caixa, "FILE", FIXTURE)
    listings, _, note = caixa.scrape(client(tmp_path, b"<title>Radware Bot Manager CAPTCHA</title>"))
    assert listings and "arquivo da Caixa de 21/12/2026" in note and "não entregou" in note


def test_the_photo_is_named_after_the_property_number():
    for x in caixa.parse(FIXTURE.read_text(encoding="latin-1")):
        number = x.url.partition("hdnimovel=")[2].strip().zfill(13)
        assert x.photos == [f"https://venda-imoveis.caixa.gov.br/fotos/F{number}21.jpg"]


def test_the_matricula_copy_is_named_after_the_property_number():
    x = caixa.parse(FIXTURE.read_text(encoding="latin-1"))[0]
    assert x.registry_url == "https://venda-imoveis.caixa.gov.br/editais/matricula/RJ/8444403497923.pdf"
    short = caixa.REGISTRY.format("12345".zfill(13))
    assert short.endswith("/RJ/0000000012345.pdf")
