import io
import time

import httpx
import pytest
from PIL import Image

from screener import photos
from screener.http import Blocked, Missing

CAIXA = "https://venda-imoveis.caixa.gov.br/fotos/F{}21.jpg"


def picture(width=640, height=480, seed=1, flat=False):
    image = Image.new("RGB", (width, height), (200, 200, 200))
    if not flat:
        for x in range(0, width, 8):
            image.paste(((x * seed) % 255, (x * 3) % 255, 90), (x, 0, x + 4, height))
    out = io.BytesIO()
    image.save(out, "JPEG")
    return out.getvalue()


class Web:
    def __init__(self, pages):
        self.pages, self.asked = pages, []

    def _response(self, url):
        self.asked.append(url)
        found = self.pages.get(url, Missing(url))
        if isinstance(found, Exception):
            raise found
        return httpx.Response(200, content=found, request=httpx.Request("GET", url))


def record(n, *links, address=None, **more):
    base = {"id": f"r{n}", "kind": "apartamento", "city": "Rio de Janeiro", "neighbourhood": "Tijuca",
            "address": address or f"Rua {n * 7}, {n}", "sources": [{"name": "Site", "url": f"https://a.example/{n}"}]}
    return base | ({"photos": list(links)} if links else {}) | more


def attach(records, web, folder, past=(), seconds=60):
    return photos.attach(records, list(past), web, folder, seconds)


@pytest.mark.parametrize("data, verdict", [
    (picture(), "ok"), (picture(150, 150), "ok"), (picture(150, 100), "bad"), (picture(1200, 200), "bad"), (picture(flat=True), "bad"),
    (b"<html>login</html>", "bad"), (b"", "bad"), (picture()[:300], "bad")])
def test_what_counts_as_a_picture(data, verdict):
    assert photos.judge(data) == verdict


def test_a_dead_link_gives_way_to_the_next_and_is_not_asked_again(tmp_path):
    web = Web({"https://a.example/2.jpg": picture()})
    r = record(1, "https://a.example/1.jpg", "https://a.example/2.jpg", "https://a.example/3.jpg")
    attach([r], web, tmp_path)
    assert r["photos"] == ["https://a.example/2.jpg", "https://a.example/3.jpg"] and r["photo"] == "anuncio"
    again = record(1, "https://a.example/1.jpg", "https://a.example/2.jpg")
    before = len(web.asked)
    attach([again], web, tmp_path)
    assert again["photos"] == ["https://a.example/2.jpg"] and len(web.asked) == before


@pytest.mark.parametrize("answer", [Blocked("403"), httpx.ReadTimeout("slow")])
def test_a_refusal_or_a_slow_server_does_not_condemn_the_photo(tmp_path, answer):
    r = record(1, "https://a.example/1.jpg")
    report = attach([r], Web({"https://a.example/1.jpg": answer}), tmp_path)
    assert r["photos"] == ["https://a.example/1.jpg"] and report["verified"] == 0


def test_a_site_that_refused_is_left_alone(tmp_path):
    web = Web({f"https://a.example/{n}.jpg": Blocked("403") for n in range(5)})
    attach([record(n, f"https://a.example/{n}.jpg") for n in range(5)], web, tmp_path)
    assert len(web.asked) == 1


def test_the_same_file_under_many_addresses_is_a_placeholder(tmp_path):
    links = [f"https://a.example/{n}.jpg" for n in range(4)]
    web = Web({u: picture() for u in links[:3]} | {links[3]: picture(seed=5)})
    records = [record(n, u) for n, u in enumerate(links, 1)]
    attach(records, web, tmp_path)
    assert ["photos" in r for r in records] == [False, False, False, True]


def test_rooms_of_one_building_may_share_a_photo(tmp_path):
    links = [f"https://a.example/{n}.jpg" for n in range(4)]
    records = [record(n, u, address=f"Rua da Quitanda, 199, Sala {n}") for n, u in enumerate(links, 1)]
    attach(records, Web({u: picture() for u in links}), tmp_path)
    assert all(r["photos"] for r in records)


def test_a_finished_ad_of_the_same_unit_lends_its_photos(tmp_path):
    where = "Rua Dona Maria, 71, Apto 302"
    old = record(9, "https://b.example/1.jpg", address=where)
    r, other_unit = record(1, address=where), record(2, address="Rua Dona Maria, 71, Apto 303")
    attach([r, other_unit], Web({"https://b.example/1.jpg": picture()}), tmp_path, [old])
    assert r["photos"] == ["https://b.example/1.jpg"] and r["photo"] == "outro_site"
    assert r["photo_sources"] == {"https://b.example/1.jpg": "outro_site"}
    assert "photos" not in other_unit  # an auctioneer's photos may show the rooms of 302


def test_the_same_matricula_counts_and_another_one_does_not(tmp_path):
    web = Web({"https://b.example/1.jpg": picture()})
    old = record(9, "https://b.example/1.jpg", address="Rua A", matricula="12345", cartorio="9º Ofício")
    same = record(1, address="Rua B", matricula="12345", cartorio="9º Ofício")
    another = record(2, address="Rua A", matricula="54321", cartorio="9º Ofício")
    attach([same, another], web, tmp_path, [old])
    assert same["photo"] == "outro_site" and another["photo"] == "nenhuma"


def test_the_building_is_shown_only_from_caixas_street_photo(tmp_path):
    neighbour = record(9, CAIXA.format(1), address="Rua Dona Maria, 71, Apto 101")
    r = record(1, address="Rua Dona Maria, 71, Apto 302")
    house = record(2, address="Rua Dona Maria, 71", kind="casa")
    elsewhere = record(3, address="Rua Dona Maria, 71, Apto 302", city="Niterói")
    attach([neighbour, r, house, elsewhere], Web({CAIXA.format(1): picture()}), tmp_path)
    assert r["photo"] == "predio" and r["photos"] == [CAIXA.format(1)]
    assert "photos" not in house and "photos" not in elsewhere


def test_an_illustrative_photo_is_said_and_never_lent(tmp_path):
    url, where = "https://b.example/1.jpg", "Rua Dona Maria, 71, Apto 302"
    old = record(9, url, address=where, photos_illustrative=[url])
    r = record(1, address=where)
    attach([r, old], Web({url: picture()}), tmp_path)
    assert old["photo"] == "ilustrativa" and "photos" not in r


def test_a_lent_photo_is_worked_out_again_on_the_next_run(tmp_path):
    url = "https://b.example/1.jpg"
    r = record(1, url, photo_sources={url: "outro_site"}, photo="outro_site")
    attach([r], Web({url: picture()}), tmp_path)
    assert "photos" not in r and "photo_sources" not in r and r["photo"] == "nenhuma"


def test_the_aerial_view_needs_better_than_the_neighbourhood(tmp_path):
    spot = {"lat": -22.9, "lon": -43.2, "source": "cnefe"}
    records = [record(n, geo=spot | {"precision": p}) for n, p in enumerate(("numero", "rua", "bairro"), 1)]
    report = attach(records, Web({}), tmp_path)
    assert [r["photo"] for r in records] == ["aerea", "aerea", "nenhuma"]
    assert report["stages"] == {"aerea": 2, "nenhuma": 1}


def test_out_of_time_keeps_the_links_unchecked(tmp_path):
    web = Web({})
    r = record(1, "https://a.example/1.jpg")
    attach([r], web, tmp_path, seconds=-1)
    assert r["photos"] and not web.asked


def test_an_old_verdict_is_checked_again(tmp_path):
    url = "https://a.example/1.jpg"
    checker = photos.Checker(Web({url: picture()}), tmp_path / "v.json", time.monotonic() + 60)
    checker.known[photos.key(url)] = ["dead", int(time.time()) - 4 * 86400, ""]
    r = record(1, url)
    photos.check_ads([r], checker)
    assert r["photos"] == [url] and checker.verdict(url) == "ok"
